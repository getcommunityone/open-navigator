{# The PK weekly_edition_item_id comes from the enforced contract in _schema_weekly_edition.yml, so there is no
   separate unique index entry for it here: it built a second, identical index (#3663).
   The GIN index lets search find past editions by their words (#4415, search_postgres.NEWSLETTER_LINE_TSV): keep its
   expression the same as the query's. An incremental run doesn't add an index to a table that exists, so the local
   warehouse got it by hand, as weekly_edition_item_text_fts_idx. #}
{{
    config(
        materialized='incremental',
        incremental_strategy='append',
        full_refresh=false,
        on_schema_change='append_new_columns',
        contract={'enforced': true},
        tags=['marts', 'serving', 'editions'],
        indexes=[
            {'columns': ['jurisdiction_id', 'week_start', 'section', 'rank_in_section']},
            {'columns': ['from_jurisdiction_id', 'source_kind', 'source_id']},
            {'columns': ["to_tsvector('english', coalesce(title, '') || ' ' || coalesce(summary, ''))"], 'type': 'gin'},
        ]
    )
}}

{%- set late_window_weeks = var('edition_late_window_weeks', 8) | int -%}
{%- set topic_limit = var('edition_topic_limit', 10) | int -%}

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
      topics          the {{ topic_limit }} most-discussed topics of the edition (edition_topic_limit, #3518): most
                      meetings first, ties by topic name, then government, then source_id; a roll-up keeps the
                      {{ topic_limit }} across all its governments, not per government. meeting_count is a plain
                      count. weekly_edition.topic_count keeps how many there were in all.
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

{% if is_incremental() %}
-- Where late records land: the first new week after the place's newest edition that already has lines. Not simply
-- the earliest new week, because a meeting loaded late for a week before the launch week adds that old week's
-- edition (int_weekly_edition__spine, #3518), and late records belong in the current edition, not in that one.
-- The newest one is found once per place (lined_edition), not by a scan of every edition for each new one.
lined_edition as materialized (
    select old.jurisdiction_id, max(old.week_start) as week_start
    from edition as old
    where old.published_at <= (select published_at from watermark)
    group by old.jurisdiction_id
),

landing as materialized (
    select ne.jurisdiction_id, min(ne.week_start) as week_start
    from new_edition as ne
    left join lined_edition as le on le.jurisdiction_id = ne.jurisdiction_id
    where ne.week_start > coalesce(le.week_start, '-infinity'::date)
    group by ne.jurisdiction_id
),
{% endif %}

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
        s.decision_count, s.meeting_count, s.decision_rank, s.sort_score, s.start_time, s.location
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

-- Two materialized steps, so a place is joined to its own governments first and then to their records. Left to choose,
-- Postgres paired every place with every record of the last weeks and ran out of temporary space.
late_member as materialized (
    select l.jurisdiction_id as edition_jurisdiction_id, l.week_start as edition_week, m.member_jurisdiction_id
    from landing as l
    inner join member as m on m.edition_jurisdiction_id = l.jurisdiction_id
),

late_candidate as materialized (
    select lm.edition_jurisdiction_id, lm.edition_week, s.*
    from late_member as lm
    inner join source as s
        on s.jurisdiction_id = lm.member_jurisdiction_id
       and s.source_kind in ('meeting', 'decision')
       and s.week_start < lm.edition_week
       and s.week_start >= lm.edition_week - {{ late_window_weeks * 7 }}
),

late_line as (
    select
        s.edition_jurisdiction_id                   as jurisdiction_id,
        s.edition_week                              as week_start,
        'analysed_since'::text                      as section,
        s.jurisdiction_id as source_jurisdiction_id, s.source_kind, s.source_id, s.meeting_key, s.title, s.summary,
        s.source_url, s.start_seconds, s.occurred_on, s.body_name, s.outcome, s.votes_yes, s.votes_no,
        s.decision_count, s.meeting_count, s.decision_rank, s.sort_score, s.start_time, s.location
    from late_candidate as s
    -- the week's edition was already published before this run
    inner join edition as old
        on old.jurisdiction_id = s.edition_jurisdiction_id and old.week_start = s.week_start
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
        s.decision_count, s.meeting_count, s.decision_rank, s.sort_score, s.start_time, s.location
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
),

-- #3518: an edition lists only its most-discussed topics; weekly_edition.topic_count keeps the full count.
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
    meeting_count::integer                                  as meeting_count,
    start_time::text                                        as start_time,
    location::text                                          as location
from capped
