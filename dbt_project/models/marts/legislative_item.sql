{#- Column indexes use dbt's indexes config, which names them per build, so a rebuild never collides with the old
    table's index names. A fixed-name "create index if not exists" post_hook is skipped on rebuild while the old table
    still holds the name, and the index is lost with it (the mdm_organization FTS drops). The title FTS index is an
    expression, which indexes can't take, so it is an unnamed post_hook: a fresh name on each new table. -#}
{{
    config(
        materialized='table',
        tags=['marts', 'legislation'],
        indexes=[
            {'columns': ['item_type', 'item_subtype']},
            {'columns': ['state_code']},
            {'columns': ['jurisdiction_id']}
        ],
        post_hook=[
            "create index on {{ this }} using gin (to_tsvector('english', coalesce(title, '')))"
        ]
    )
}}

/*
    gold.legislative_item: bills, resolutions, ordinances and ballot measures in one list (#2892, #2829).

    GRAIN: one row per legislative item per government per source.
    PK   : legislative_item_id = md5(source | source id)
    FK   : jurisdiction_id -> jurisdictions; exactly one detail key (bill_uid -> bills,
           local_legislation_id -> local_legislation, ballot_measure_result_id -> ballot_measure_result),
           matching the source (CHECKs in _schema_legislative_item.yml).
    Design: web_docs/docs/development/legislative-item-model.md

    bills            classification bill / proposed bill / constitutional amendment / resolution / joint resolution /
                     concurrent resolution; appointments, nominations, proclamations, memorials and the rest are left
                     out, and so are the 106,657 bills with no state (Congress, DC, territories): level is "state".
                     status: latest_action_description through the ordered regexes of seed legislative_item_status_map;
                     no match is null, except "sine die" (#2898): a bill whose session ended with it and that never
                     passed a chamber (no OpenStates latest_passage_date) is failed; one that passed a chamber stays
                     null, because a resolution adopted by one chamber is complete and a bill may have passed one. A resolution is never enacted or vetoed (the decision page's table): signed
                     becomes passed, a veto stays null with the words in status_raw.
    ballot measures  status from passed / is_upcoming (seed): voters' result first, else qualified.
    local            local_legislation as built (status already the shared list).
*/

with

states as (
    select jurisdiction_id as state_code, name as state
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'state'
),

bill_desc as (
    select d.description, m.status
    from (
        select distinct lower(trim(latest_action_description)) as description
        from {{ ref('bills') }}
        where latest_action_description is not null
    ) d
    left join lateral (
        select s.status
        from {{ ref('legislative_item_status_map') }} s
        where s.source = 'bills' and d.description ~ s.raw_status
        order by s.priority
        limit 1
    ) m on true
),

bill as (
    select
        b.bill_uid,
        b.classification ->> 0                                   as cls,
        b.identifier,
        b.title,
        b.state_code,
        b.jurisdiction_id,
        b.latest_action_date,
        b.latest_action_description,
        coalesce(
            d.status,
            case when lower(b.latest_action_description) ~ '\msine die\M' and sb.latest_passage_date is null
                 then 'failed' end
        )                                                        as raw_map
    from {{ ref('bills') }} b
    left join bill_desc d on d.description = lower(trim(b.latest_action_description))
    left join {{ ref('stg_openstates__bill') }} sb on sb.ocd_bill_id = b.ocd_bill_id
    where b.classification ->> 0 in ('bill', 'proposed bill', 'constitutional amendment', 'resolution',
                                     'joint resolution', 'concurrent resolution')
      and b.state_code is not null
),

bill_items as (
    select
        md5('bills|' || b.bill_uid)                              as legislative_item_id,
        case when b.cls like '%resolution' then 'resolution' else 'bill' end as item_type,
        case b.cls when 'bill' then 'bill'
                   when 'proposed bill' then 'proposed_bill'
                   when 'constitutional amendment' then 'constitutional_amendment'
                   when 'resolution' then 'simple'
                   when 'joint resolution' then 'joint'
                   when 'concurrent resolution' then 'concurrent' end as item_subtype,
        'state'                                                  as level,
        b.jurisdiction_id,
        b.state_code,
        st.state,
        b.identifier,
        b.title,
        null::text                                               as summary,
        case when b.cls like '%resolution' and b.raw_map = 'enacted' then 'passed'
             when b.cls like '%resolution' and b.raw_map = 'vetoed' then null
             else b.raw_map end                                  as status,
        b.latest_action_description                              as status_raw,
        null::date                                               as introduced_date,
        case when b.raw_map in ('enacted', 'vetoed', 'failed', 'passed') then b.latest_action_date end as final_action_date,
        null::date                                               as effective_date,
        'bills'                                                  as source,
        null::text                                               as source_url,
        b.bill_uid,
        null::text                                               as local_legislation_id,
        null::text                                               as ballot_measure_result_id
    from bill b
    left join states st on st.state_code = b.state_code
),

ballot_items as (
    select
        md5('ballot_measure_result|' || r.ballot_measure_result_id) as legislative_item_id,
        'ballot_measure'                                         as item_type,
        case lower(r.measure_type) when 'legislative referendum' then 'legislative_referendum'
                                   when 'initiative' then 'initiative'
                                   when 'popular referendum' then 'popular_referendum'
                                   else 'other' end              as item_subtype,
        'state'                                                  as level,
        r.state_code                                             as jurisdiction_id,
        r.state_code,
        r.state,
        r.ballot_label                                           as identifier,
        r.measure_title                                          as title,
        r.measure_summary                                        as summary,
        m.status,
        case when r.passed is not null then 'passed: ' || r.passed::text
             when r.is_upcoming then 'upcoming'
             -- #2172: a past measure whose result isn't loaded has no status (null, never 'qualified'); say why here
             when r.passed is null and r.is_upcoming is not true then 'result_not_loaded' end as status_raw,
        null::date                                               as introduced_date,
        case when r.passed is not null then r.election_date end  as final_action_date,
        null::date                                               as effective_date,
        'ballot_measure_result'                                  as source,
        r.source_url,
        null::text                                               as bill_uid,
        null::text                                               as local_legislation_id,
        r.ballot_measure_result_id
    from {{ ref('ballot_measure_result') }} r
    left join {{ ref('legislative_item_status_map') }} m
      on m.source = 'ballot_measure_result'
     and m.raw_status = case when r.passed is not null then 'passed:' || r.passed::text
                             when r.is_upcoming then 'upcoming' end
),

local_items as (
    select
        md5('local_legislation|' || l.local_legislation_id)      as legislative_item_id,
        l.item_type,
        l.item_subtype,
        'local'                                                  as level,
        l.jurisdiction_id,
        l.state_code,
        l.state,
        l.identifier,
        l.title,
        null::text                                               as summary,
        m.status,
        l.status_raw,
        l.introduced_date,
        l.final_action_date,
        null::date                                               as effective_date,
        'local_legislation'                                      as source,
        l.source_url,
        null::text                                               as bill_uid,
        l.local_legislation_id,
        null::text                                               as ballot_measure_result_id
    from {{ ref('local_legislation') }} l
    left join {{ ref('legislative_item_status_map') }} m
      on m.source = 'local_legislation' and m.raw_status = l.status
)

select * from bill_items
union all
select * from ballot_items
union all
select * from local_items
