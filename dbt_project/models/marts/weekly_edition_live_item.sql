{{
    config(
        materialized='table',
        contract={'enforced': true},
        tags=['marts', 'serving', 'editions'],
        indexes=[
            {'columns': ['jurisdiction_id', 'week_start', 'section', 'rank_in_section']},
        ]
    )
}}

{%- set topic_limit = var('edition_topic_limit', 10) | int -%}

/*
    weekly_edition_live_item: the week in progress, so far (#4584). The website is current; the newsletter is weekly.

    GRAIN: one row per (jurisdiction_id, week_start, section, source_id). PK weekly_edition_live_item_id = md5 of those.
    FK jurisdiction_id -> jurisdictions; FK from_jurisdiction_id -> jurisdictions.

    weekly_edition_item publishes a week's lines once the week has ended, and never changes them. This table holds the
    lines of the week that hasn't ended yet (the Monday after weekly_edition_last_week(), normally this week), for every
    place that has editions, built from the same records (int_weekly_edition__source) and the same rules: decisions
    (up to 10 per government), meetings, the edition_topic_limit most-discussed topics, and next week's agenda items.
    It is rebuilt on every run, so it shows what the warehouse holds as of the last run, and it never feeds the
    newsletter: GET /api/editions lists it only with include_live=true.

    No analysed_since section: anything late for an earlier week goes to that place's next published edition, as
    weekly_edition_item describes.
*/

with live_week as (
    select ({{ weekly_edition_last_week() }} + 7)::date as week_start
),

member as (
    select m.edition_jurisdiction_id, m.member_jurisdiction_id
    from {{ ref('int_weekly_edition__member') }} as m
    -- Only places that have editions: the live week is shown beside them.
    where exists (
        select 1 from {{ ref('weekly_edition') }} as e where e.jurisdiction_id = m.edition_jurisdiction_id
    )
),

source as (
    select s.*
    from {{ ref('int_weekly_edition__source') }} as s
    cross join live_week as lw
    where s.source_url is not null
      and s.week_start = lw.week_start
),

line as (
    select
        m.edition_jurisdiction_id                   as jurisdiction_id,
        s.week_start,
        case s.source_kind
            when 'decision' then 'decisions'
            when 'meeting' then 'meetings'
            when 'topic' then 'topics'
            when 'upcoming' then 'next_week'
        end                                         as section,
        s.jurisdiction_id as source_jurisdiction_id, s.source_kind, s.source_id, s.meeting_key, s.title, s.summary,
        s.source_url, s.start_seconds, s.occurred_on, s.body_name, s.outcome, s.votes_yes, s.votes_no,
        s.decision_count, s.meeting_count, s.decision_rank, s.sort_score, s.start_time, s.location
    from member as m
    inner join source as s on s.jurisdiction_id = m.member_jurisdiction_id
    where s.source_kind <> 'decision' or s.decision_rank <= 10
),

named as (
    select
        l.*,
        (l.source_jurisdiction_id = l.jurisdiction_id)              as is_own,
        coalesce(j.display_name, j.name)                            as from_name,
        case l.section
            when 'decisions' then row_number() over (
                partition by l.jurisdiction_id, l.week_start, l.section, l.source_jurisdiction_id
                order by l.decision_rank, l.source_id)
            when 'topics' then row_number() over (
                partition by l.jurisdiction_id, l.week_start, l.section, l.source_jurisdiction_id
                order by l.meeting_count desc, l.title, l.source_id)
            else row_number() over (
                partition by l.jurisdiction_id, l.week_start, l.section, l.source_jurisdiction_id
                order by l.occurred_on, l.title, l.source_id)
        end                                                         as member_rank
    from line as l
    left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = l.source_jurisdiction_id
),

deduped as (
    select distinct on (jurisdiction_id, week_start, section, source_id) *
    from named
    order by jurisdiction_id, week_start, section, source_id, is_own desc, from_name
),

topic_pick as (
    select
        d.*,
        case when d.section = 'topics' then row_number() over (
            partition by d.jurisdiction_id, d.week_start, d.section
            order by d.meeting_count desc nulls last, d.title, d.source_jurisdiction_id, d.source_id)
        end                                                         as topic_pick
    from deduped as d
),

capped as (
    select *
    from topic_pick
    where section <> 'topics' or topic_pick <= {{ topic_limit }}
)

select
    md5(jurisdiction_id || '|' || week_start::text || '|' || section || '|' || source_id)::text
                                                            as weekly_edition_live_item_id,
    jurisdiction_id::text                                   as jurisdiction_id,
    week_start::date                                        as week_start,
    section::text                                           as section,
    row_number() over (
        partition by jurisdiction_id, week_start, section
        order by is_own desc, from_name, source_jurisdiction_id, member_rank
    )::integer                                              as rank_in_section,
    source_jurisdiction_id::text                            as from_jurisdiction_id,
    title::text                                             as title,
    summary::text                                           as summary,
    source_kind::text                                       as source_kind,
    source_id::text                                         as source_id,
    source_url::text                                        as source_url,
    start_seconds::integer                                  as start_seconds,
    occurred_on::date                                       as occurred_on,
    body_name::text                                         as body_name,
    outcome::text                                           as outcome,
    votes_yes::integer                                      as votes_yes,
    votes_no::integer                                       as votes_no,
    decision_count::integer                                 as decision_count,
    meeting_count::integer                                  as meeting_count,
    start_time::text                                        as start_time,
    location::text                                          as location,
    now()::timestamptz                                      as built_at
from capped
