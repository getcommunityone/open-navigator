{{
    config(
        materialized='incremental',
        incremental_strategy='append',
        full_refresh=false,
        on_schema_change='append_new_columns',
        contract={'enforced': true},
        tags=['marts', 'serving', 'editions'],
        indexes=[
            {'columns': ['weekly_edition_item_id'], 'unique': True},
            {'columns': ['jurisdiction_id', 'week_start', 'section', 'rank_in_section']},
            {'columns': ['from_jurisdiction_id', 'source_kind', 'source_id']},
        ]
    )
}}

{%- set late_window_weeks = var('edition_late_window_weeks', 8) | int -%}

/*
    weekly_edition_item: one row per line of a weekly edition (#3511, weekly-edition-design.md).

    GRAIN: one row per (jurisdiction_id, week_start, section, source_id). PK weekly_edition_item_id = md5 of those.
    FK (jurisdiction_id, week_start) -> weekly_edition; FK from_jurisdiction_id -> jurisdictions.

    Every title and summary is copied from int_weekly_edition__source (the analysis, the recording, the topic link
    or the agenda item), and every line keeps that record's source_url; a record with no link is counted in the
    edition but gets no line.

    Sections, for each government in the edition (the place itself, or for a county roll-up the county and each
    place in it, the county first, then the places by name):
      decisions       up to 10 scored decisions that week, most noteworthy first (decision_rank)
      meetings        every recorded meeting that week, by date
      topics          every topic that came up that week, most meetings first (meeting_count is a plain count)
      next_week       agenda items, hearings and meetings in the following week, by date
      analysed_since  see below

    PUBLISHED LINES DON'T CHANGE. Like weekly_edition this is append-only and never full-refreshed. A run writes the
    lines of the editions published since the last editions that have lines (on the first build, all of them).

    LATE ANALYSIS. A meeting or decision that reaches the warehouse after its week's edition was published is not
    added to that edition. It goes into the next edition this run writes for the same place, under analysed_since:
      - a recorded meeting that no published line of that government shows;
      - a decision no published line shows, whose meeting was not yet analysed when it was published (its meeting
        line had no decision_count) or was not shown at all.
    Only weeks within edition_late_window_weeks ({{ late_window_weeks }}) of the new edition count, so a newly
    loaded archive doesn't flood one edition with years of old meetings.
*/

with edition as (
    select jurisdiction_id, week_start, edition_kind, published_at
    from {{ ref('weekly_edition') }}
),

{% if is_incremental() %}
-- The newest edition that already has lines; editions published after it get theirs now.
watermark as (
    select coalesce(max(e.published_at), '-infinity'::timestamptz) as published_at
    from edition as e
    where exists (
        select 1 from {{ this }} as i
        where i.jurisdiction_id = e.jurisdiction_id and i.week_start = e.week_start
    )
),
{% else %}
watermark as (
    select '-infinity'::timestamptz as published_at
),
{% endif %}

new_edition as (
    select e.*
    from edition as e
    cross join watermark as w
    where e.published_at > w.published_at
),

-- The first new week of each edition: where late records land.
landing as (
    select jurisdiction_id, min(week_start) as week_start
    from new_edition
    group by jurisdiction_id
),

member as (
    select m.edition_jurisdiction_id, m.member_jurisdiction_id
    from {{ ref('int_weekly_edition__member') }} as m
    where m.edition_jurisdiction_id in (select jurisdiction_id from new_edition)
),

source as (
    select *
    from {{ ref('int_weekly_edition__source') }}
    where source_url is not null
),

week_line as (
    select
        ne.jurisdiction_id,
        ne.week_start,
        case s.source_kind
            when 'decision' then 'decisions'
            when 'meeting' then 'meetings'
            when 'topic' then 'topics'
            when 'upcoming' then 'next_week'
        end                                         as section,
        s.jurisdiction_id as source_jurisdiction_id, s.source_kind, s.source_id, s.meeting_key, s.title, s.summary,
        s.source_url, s.start_seconds, s.occurred_on, s.body_name, s.outcome, s.votes_yes, s.votes_no,
        s.decision_count, s.meeting_count, s.decision_rank, s.sort_score
    from new_edition as ne
    inner join member as m on m.edition_jurisdiction_id = ne.jurisdiction_id
    inner join source as s on s.jurisdiction_id = m.member_jurisdiction_id and s.week_start = ne.week_start
    where s.source_kind <> 'decision' or s.decision_rank <= 10
),

{% if is_incremental() %}
-- What each government already has on a published line, in any edition.
published as (
    select distinct i.from_jurisdiction_id, i.source_kind, i.source_id, i.decision_count
    from {{ this }} as i
),

published_meeting as (
    select from_jurisdiction_id, source_id as meeting_key, bool_or(decision_count is not null) as was_analysed
    from published
    where source_kind = 'meeting'
    group by 1, 2
),

late_line as (
    select
        l.jurisdiction_id,
        l.week_start,
        'analysed_since'::text                      as section,
        s.jurisdiction_id as source_jurisdiction_id, s.source_kind, s.source_id, s.meeting_key, s.title, s.summary,
        s.source_url, s.start_seconds, s.occurred_on, s.body_name, s.outcome, s.votes_yes, s.votes_no,
        s.decision_count, s.meeting_count, s.decision_rank, s.sort_score
    from landing as l
    inner join member as m on m.edition_jurisdiction_id = l.jurisdiction_id
    inner join source as s
        on s.jurisdiction_id = m.member_jurisdiction_id
       and s.source_kind in ('meeting', 'decision')
       and s.week_start < l.week_start
       and s.week_start >= l.week_start - {{ late_window_weeks * 7 }}
    -- the week's edition was already published before this run
    inner join edition as old
        on old.jurisdiction_id = l.jurisdiction_id and old.week_start = s.week_start
       and old.published_at <= (select published_at from watermark)
    left join published_meeting as pm
        on pm.from_jurisdiction_id = s.jurisdiction_id and pm.meeting_key = s.meeting_key
    where not exists (
            select 1 from published as p
            where p.from_jurisdiction_id = s.jurisdiction_id
              and p.source_kind = s.source_kind and p.source_id = s.source_id
        )
      and (
            s.source_kind = 'meeting'
            or (s.meeting_key is not null and coalesce(pm.was_analysed, false) = false)
        )
),
{% else %}
late_line as (
    select
        null::text as jurisdiction_id, null::date as week_start, null::text as section,
        s.jurisdiction_id as source_jurisdiction_id, s.source_kind, s.source_id, s.meeting_key, s.title, s.summary,
        s.source_url, s.start_seconds, s.occurred_on, s.body_name, s.outcome, s.votes_yes, s.votes_no,
        s.decision_count, s.meeting_count, s.decision_rank, s.sort_score
    from source as s
    where false
),
{% endif %}

line as (
    select * from week_line
    union all
    select * from late_line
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
            when 'meetings' then row_number() over (
                partition by l.jurisdiction_id, l.week_start, l.section, l.source_jurisdiction_id
                order by l.occurred_on, l.title, l.source_id)
            when 'topics' then row_number() over (
                partition by l.jurisdiction_id, l.week_start, l.section, l.source_jurisdiction_id
                order by l.meeting_count desc, l.title, l.source_id)
            when 'next_week' then row_number() over (
                partition by l.jurisdiction_id, l.week_start, l.section, l.source_jurisdiction_id
                order by l.occurred_on, l.title, l.source_id)
            else row_number() over (
                partition by l.jurisdiction_id, l.week_start, l.section, l.source_jurisdiction_id
                order by (l.source_kind = 'decision') desc, l.sort_score desc nulls last, l.occurred_on,
                         l.source_id)
        end                                                         as member_rank
    from line as l
    left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = l.source_jurisdiction_id
),

deduped as (
    select distinct on (jurisdiction_id, week_start, section, source_id) *
    from named
    order by jurisdiction_id, week_start, section, source_id, is_own desc, from_name
)

select
    md5(jurisdiction_id || '|' || week_start::text || '|' || section || '|' || source_id)::text
                                                            as weekly_edition_item_id,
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
    meeting_count::integer                                  as meeting_count
from deduped
