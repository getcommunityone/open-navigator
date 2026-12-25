{#- Indexes use dbt's indexes config (named per build). A fixed-name "create index if not exists" post_hook is skipped on rebuild while the old table holds the name, and the index is lost with it (#2900). -#}
{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'serving', 'meeting_body'],
        indexes=[
            {'columns': ['state_code', 'jurisdiction_name', 'body_type']},
            {'columns': ['jurisdiction_id', 'body_type']}
        ]
    )
}}

/*
    The body that held each recorded meeting (#2821). GRAIN: one row per recorded meeting (int_recorded_meeting),
    keyed by video_id. body_type is null when no source names the body.

    Each meeting's candidate names (int_meeting_body__name, plus its title at rank 4) are mapped to a type:
      - LocalView's meeting_type through the meeting_body_type_localview seed (exact match);
      - every other name through the meeting_body_type_pattern seed, first matching pattern by priority. A pattern
        whose type is 'none' marks a portal or listing name ("Meeting Portal", "Boards & Commissions"): it matches
        first and sets no type, so the next source decides.
    The best-ranked candidate with a type wins. 'governing_board' ("Board of Commissioners / Supervisors / Trustees")
    is resolved by the government: the county commission in a county, the school board in a school district, else the
    council. When every deterministic source is null, stg_jev__meeting_body supplies a fallback gated on
    jev_body_type_question_version and jev_body_type_min_confidence. Design: web_docs/docs/development/meeting-body-filter.md.
*/

with meetings as (
    select * from {{ ref('int_recorded_meeting') }}
),

names as (
    select video_id, body_source, source_rank, body_name
    from {{ ref('int_meeting_body__name') }}

    union all

    select video_id, 'title', 4, title
    from meetings
    where nullif(trim(title), '') is not null
),

candidates as (
    select n.*
    from names as n
    inner join meetings as m on m.video_id = n.video_id
),

localview_map as (
    select upper(trim(localview_meeting_type)) as localview_meeting_type, body_type
    from {{ ref('meeting_body_type_localview') }}
),

patterns as (
    select priority::int as priority, pattern, body_type
    from {{ ref('meeting_body_type_pattern') }}
),

classified as (
    select
        c.video_id,
        c.body_source,
        c.source_rank,
        c.body_name,
        case
            when c.body_source = 'localview' then lm.body_type
            else (
                select p.body_type
                from patterns as p
                where c.body_name ~* p.pattern
                order by p.priority
                limit 1
            )
        end as raw_type
    from candidates as c
    left join localview_map as lm
        on c.body_source = 'localview'
       and lm.localview_meeting_type = upper(trim(c.body_name))
),

best as (
    select distinct on (video_id) video_id, body_source, body_name, raw_type
    from classified
    where raw_type is not null
      and raw_type <> 'none'
    order by video_id, source_rank, body_source, body_name
),

resolved as (
    select
        m.video_id,
        m.jurisdiction_id,
        m.jurisdiction_name,
        m.state_code,
        m.state,
        m.meeting_date,
        case
            when b.raw_type is not null and b.raw_type <> 'governing_board' then b.raw_type
            when b.raw_type = 'governing_board' and m.jurisdiction_type ilike '%county%' then 'county_commission'
            when b.raw_type = 'governing_board' and m.jurisdiction_type ilike '%school%' then 'school_board'
            when b.raw_type = 'governing_board' then 'council'
            when j.body_type is not null then j.body_type
            else null
        end as body_type,
        case
            when b.raw_type is not null then b.body_name
            else null
        end as body_name,
        case
            when b.raw_type is not null then b.body_source
            when j.body_type is not null then 'jev'
            else null
        end as body_source
    from meetings as m
    left join best as b on b.video_id = m.video_id
    left join (
        select video_id, body_type
        from {{ ref('stg_jev__meeting_body') }}
        where body_type is not null
          and body_type <> 'unknown'
          and question_version = '{{ var("jev_body_type_question_version", "2f41705cb516") }}'
          and body_type_confidence >= {{ var('jev_body_type_min_confidence', 0.7) }}
    ) as j on j.video_id = m.video_id
)

select
    r.video_id::text            as video_id,
    r.jurisdiction_id::text     as jurisdiction_id,
    r.jurisdiction_name::text   as jurisdiction_name,
    r.state_code::text          as state_code,
    r.state::text               as state,
    r.meeting_date::date        as meeting_date,
    r.body_type::text           as body_type,
    l.body_type_label::text     as body_type_label,
    r.body_name::text           as body_name,
    r.body_source::text         as body_source
from resolved as r
left join {{ ref('meeting_body_type_label') }} as l on l.body_type = r.body_type
