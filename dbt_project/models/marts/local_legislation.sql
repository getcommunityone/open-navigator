/*
    gold.local_legislation: ordinances and resolutions passed by a city, county or other local body (#2827, #2829).

    GRAIN: one row per item per government: local_legislation_id = md5(government | item_type | normalized number).
      government = our jurisdiction_id when a source knows it, else the state and the name from the source.
      The same number in the same government from Open Publica and from event_bill is one item.
    PK   : local_legislation_id
    FK   : jurisdiction_id -> jurisdictions (null when the government isn't matched)
    Design: web_docs/docs/development/legislative-item-model.md

    status, from the item's actions (int_local_legislation__mention), never guessed:
      the latest adopted or failed action decides: adopted -> passed, failed -> failed;
      "enacted" only when the source says signed or in effect, and never for a resolution;
      no decisive action: second reading, postponed, referred -> pending; introduced, first reading -> introduced;
      only "other" -> null. status_raw is the source's words for the action that decided it.
    Dates: introduced_date is the earliest meeting, final_action_date the date of the latest adopted or failed action.
*/

with

m as (
    select * from {{ ref('int_local_legislation__mention') }}
),

ranked as (
    select
        m.*,
        row_number() over (
            partition by m.local_legislation_id
            order by (m.action in ('adopted', 'failed')) desc, m.meeting_date desc nulls last, m.source desc
        ) as decisive_rank,
        row_number() over (
            partition by m.local_legislation_id
            order by m.meeting_date desc nulls last, m.source desc
        ) as latest_rank,
        row_number() over (
            partition by m.local_legislation_id
            order by (m.title is null), (m.source = 'event_bill') desc, m.meeting_date nulls last
        ) as title_rank,
        row_number() over (
            partition by m.local_legislation_id
            order by (m.source = 'event_bill') desc, m.meeting_date nulls last
        ) as type_rank,
        row_number() over (
            partition by m.local_legislation_id
            order by (m.jurisdiction_id is null), m.meeting_date desc nulls last
        ) as place_rank,
        row_number() over (
            partition by m.local_legislation_id
            order by (m.source_url is null), m.meeting_date nulls last
        ) as url_rank,
        row_number() over (
            partition by m.local_legislation_id
            order by m.meeting_date nulls last, m.source desc
        ) as first_rank
    from m
),

agg as (
    select
        local_legislation_id,
        count(*)                                                       as action_count,
        min(meeting_date)                                              as introduced_date,
        max(meeting_date) filter (where action in ('adopted', 'failed')) as final_action_date,
        bool_or(action = 'adopted')                                    as any_adopted,
        bool_or(action in ('second_reading', 'postponed', 'referred')) as any_pending,
        bool_or(action in ('introduced', 'first_reading'))             as any_introduced
    from m
    group by 1
),

pick as (
    select
        local_legislation_id,
        max(item_type) filter (where type_rank = 1)                    as item_type,
        max(item_subtype) filter (where type_rank = 1)                 as item_subtype,
        max(normalized_number) filter (where type_rank = 1)            as normalized_number,
        max(jurisdiction_id) filter (where place_rank = 1)             as jurisdiction_id,
        max(jurisdiction_name) filter (where place_rank = 1)           as jurisdiction_name,
        max(state_code) filter (where place_rank = 1)                  as state_code,
        max(state) filter (where place_rank = 1)                       as state,
        max(title) filter (where title_rank = 1)                       as title,
        max(source_url) filter (where url_rank = 1)                    as source_url,
        max(source) filter (where first_rank = 1)                      as first_seen_source,
        max(action) filter (where decisive_rank = 1)                   as decisive_action,
        bool_or(enacted_signal) filter (where decisive_rank = 1)       as decisive_enacted,
        max(status_raw) filter (where decisive_rank = 1)               as decisive_raw,
        max(video_id) filter (where latest_rank = 1)                   as latest_video_id,
        max(status_raw) filter (where latest_rank = 1)                 as latest_raw
    from ranked
    group by 1
)

select
    p.local_legislation_id::text                                       as local_legislation_id,
    p.item_type::text                                                  as item_type,
    p.item_subtype::text                                               as item_subtype,
    p.jurisdiction_id::text                                            as jurisdiction_id,
    p.jurisdiction_name::text                                          as jurisdiction_name,
    p.state_code::text                                                 as state_code,
    p.state::text                                                      as state,
    (initcap(p.item_type) || ' ' || p.normalized_number)::text         as identifier,
    p.normalized_number::text                                          as normalized_number,
    p.title::text                                                      as title,
    (case
        when p.decisive_action = 'adopted' and p.decisive_enacted and p.item_type = 'ordinance' then 'enacted'
        when p.decisive_action = 'adopted' then 'passed'
        when p.decisive_action = 'failed' then 'failed'
        when a.any_pending then 'pending'
        when a.any_introduced then 'introduced'
     end)::text                                                        as status,
    (case when p.decisive_action in ('adopted', 'failed') then p.decisive_raw else p.latest_raw end)::text as status_raw,
    a.introduced_date::date                                            as introduced_date,
    a.final_action_date::date                                          as final_action_date,
    mbt.body_type::text                                                as body_type,
    p.source_url::text                                                 as source_url,
    p.first_seen_source::text                                          as first_seen_source,
    a.action_count::integer                                            as action_count
from pick p
join agg a using (local_legislation_id)
left join {{ ref('meeting_body_type') }} mbt on mbt.video_id = p.latest_video_id
