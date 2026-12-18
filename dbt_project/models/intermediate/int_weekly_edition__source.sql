{{
    config(
        materialized='table',
        tags=['intermediate', 'editions'],
        indexes=[
            {'columns': ['jurisdiction_id', 'week_start']},
            {'columns': ['source_kind', 'source_id']},
            {'columns': ['meeting_key']},
        ]
    )
}}

{%- set earliest_week = var('edition_earliest_week', '2006-01-02') -%}

/*
    int_weekly_edition__source: every record a weekly edition can show, placed on its government and week (#3511,
    weekly-edition-design.md). weekly_edition counts these and weekly_edition_item copies them; neither recomputes
    them, so the counts and the lines agree.

    GRAIN: one row per (source_kind, source_id, jurisdiction_id). PK: weekly_edition_source_id (md5 of the three).
    week_start is the Monday of the week the record belongs to (date_trunc('week') in Postgres starts on Monday).

    source_kind:
      - meeting: a recorded meeting (int_weekly_edition__meeting: the same meetings recorded_meeting_year counts).
        Only meetings whose government resolves to jurisdictions. title: the recent-meeting title
        (recent_transcribed_meeting), else the recording's own title, else the analysed meeting's body. body_name: the
        body from the analysis (event_meeting, any analysis, as item_interestingness reads them; meeting_browse serves
        only the publishable subset). decision_count: the meeting's scored decisions (item_interestingness); null
        when the meeting has no analysis yet, which is what "still being analysed" counts. source_url: the recording.
      - decision: a scored decision (item_interestingness) with a government and a date. title and summary are the
        analysis's own; outcome and votes where the analysis has them; body_name is the meeting's body
        (event_meeting). Its week is
        the week of occurred_at. source_url: the meeting's recording. start_seconds is null: decisions carry no
        moment in the recording yet. decision_rank orders a government's decisions in a week, most noteworthy first
        (interestingness_score).
      - topic: one row per (government, week, topic) from topic_transcript_link over that week's recorded meetings.
        meeting_count is the number of meetings it came up in (a plain count, never a trend). source_url and
        start_seconds come from the link with the most keyword hits; source_id is that link's id. summary is null:
        transcript passages are garbled caption text and can name residents, so none is served at launch (#3555).
      - upcoming: one agenda item, hearing or meeting from topic_upcoming, once per government, date and agenda link
        (scheme, www. and case ignored) and once per government, date and title (#3555). Only items with their own
        title (not the body name it falls back to) and not organization events. week_start is the week BEFORE the
        item's week, because an edition shows next week's items. summary and body_name are null (#3555).
    A record with no link (source_url null) is kept here so the edition still counts it; weekly_edition_item gives it
    no line, because every line links to its record. Dates before edition_earliest_week ({{ earliest_week }}) are
    treated as wrong source dates and left out (int_weekly_edition__meeting does the same for meetings).
*/

with copy_of as not materialized (
    select copy_id, meeting_key from {{ ref('int_weekly_edition__meeting_copy') }}
),

recorded as not materialized (
    select * from {{ ref('int_weekly_edition__meeting') }}
),

-- Scored decisions per analysed meeting (item_interestingness is what the decision lines and counts read).
scored as (
    select meeting_id as event_meeting_id, count(*)::integer as decision_count
    from {{ ref('item_interestingness') }}
    where meeting_id is not null
    group by meeting_id
),

-- An analysed meeting: an event_meeting row (any analysis, as item_interestingness reads them; meeting_browse shows
-- only the publishable subset), with its body and scored decisions. The newest analysis of a video wins.
analysis as not materialized (
    select distinct on (em.video_id)
        em.event_meeting_id, em.video_id, nullif(trim(em.body_name), '') as body_name,
        coalesce(sc.decision_count, 0) as decision_count
    from {{ ref('event_meeting') }} as em
    left join scored as sc on sc.event_meeting_id = em.event_meeting_id
    where em.video_id is not null
    order by em.video_id, em.extracted_at desc nulls last, em.event_meeting_id desc
),

analysed as not materialized (
    select distinct on (o.meeting_key)
        o.meeting_key, an.event_meeting_id, an.body_name, an.decision_count
    from analysis as an
    inner join copy_of as o on o.copy_id = an.video_id
    order by o.meeting_key, an.decision_count desc, an.event_meeting_id desc
),

-- The recording link of an analysed meeting's own video (a decision whose meeting isn't a recorded meeting).
analysis_link as not materialized (
    select an.event_meeting_id,
        coalesce(
            (select d.video_url from {{ ref('event_documents') }} as d
             where d.video_id = an.video_id and d.document_type = 'transcript' and nullif(trim(d.video_url), '') is not null
             order by d.content_length desc nulls last limit 1),
            case when an.video_id ~ '^[A-Za-z0-9_-]{11}$' then 'https://www.youtube.com/watch?v=' || an.video_id end
        ) as video_url
    from {{ ref('event_meeting') }} as an
    where an.video_id is not null
),

recent_title as not materialized (
    select o.meeting_key, max(rt.meeting_title) as meeting_title
    from {{ ref('recent_transcribed_meeting') }} as rt
    inner join copy_of as o on o.copy_id = rt.video_id
    group by o.meeting_key
),

meeting as not materialized (
    select
        'meeting'::text                                         as source_kind,
        r.meeting_key                                           as source_id,
        r.jurisdiction_id,
        r.week_start,
        r.meeting_key,
        coalesce(rt.meeting_title, r.title, a.body_name)        as title,
        null::text                                              as summary,
        r.video_url                                             as source_url,
        null::integer                                           as start_seconds,
        r.meeting_date                                          as occurred_on,
        a.body_name                                             as body_name,
        null::text                                              as outcome,
        null::integer                                           as votes_yes,
        null::integer                                           as votes_no,
        a.decision_count::integer                               as decision_count,
        null::integer                                           as meeting_count,
        null::integer                                           as decision_rank,
        null::double precision                                  as sort_score,
        null::text                                              as start_time,
        null::text                                              as location
    from recorded as r
    left join analysed as a on a.meeting_key = r.meeting_key
    left join recent_title as rt on rt.meeting_key = r.meeting_key
    where r.jurisdiction_id is not null
),

decision_base as (
    select
        ii.event_decision_id,
        ii.jurisdiction_id,
        ii.occurred_at,
        ii.title,
        ii.summary,
        ii.outcome,
        ii.votes_yes,
        ii.votes_no,
        ii.interestingness_score,
        nullif(trim(em.body_name), '')                          as body_name,
        o.meeting_key,
        coalesce(rm.video_url, al.video_url)                    as source_url
    from {{ ref('item_interestingness') }} as ii
    left join {{ ref('event_meeting') }} as em on em.event_meeting_id = ii.meeting_id
    left join copy_of as o on o.copy_id = em.video_id
    left join recorded as rm on rm.meeting_key = o.meeting_key
    left join analysis_link as al on al.event_meeting_id = ii.meeting_id
    where ii.jurisdiction_id is not null
      and ii.occurred_at is not null
      and ii.occurred_at <= current_date
      and ii.occurred_at >= '{{ earliest_week }}'::date
),

decision as (
    select
        'decision'::text                                        as source_kind,
        d.event_decision_id                                     as source_id,
        d.jurisdiction_id,
        date_trunc('week', d.occurred_at)::date                 as week_start,
        d.meeting_key,
        d.title,
        d.summary,
        d.source_url,
        null::integer                                           as start_seconds,
        d.occurred_at                                           as occurred_on,
        d.body_name,
        d.outcome,
        d.votes_yes,
        d.votes_no,
        null::integer                                           as decision_count,
        null::integer                                           as meeting_count,
        row_number() over (
            partition by d.jurisdiction_id, date_trunc('week', d.occurred_at)
            order by d.interestingness_score desc nulls last, d.event_decision_id
        )::integer                                              as decision_rank,
        d.interestingness_score                                 as sort_score,
        null::text                                              as start_time,
        null::text                                              as location
    from decision_base as d
),

topic_link as (
    select
        m.jurisdiction_id,
        m.week_start,
        l.topic_id,
        l.topic_transcript_link_id,
        o.meeting_key,
        l.n_keyword_hits,
        nullif(trim(l.video_url), '')                           as video_url,
        l.start_seconds,
        m.occurred_on
    from {{ ref('topic_transcript_link') }} as l
    inner join copy_of as o on o.copy_id = l.video_id
    inner join meeting as m on m.meeting_key = o.meeting_key
),

topic_best as (
    select distinct on (jurisdiction_id, week_start, topic_id) *
    from topic_link
    where video_url is not null
    order by jurisdiction_id, week_start, topic_id, n_keyword_hits desc nulls last, topic_transcript_link_id
),

topic_meetings as (
    select jurisdiction_id, week_start, topic_id, count(distinct meeting_key)::integer as meeting_count
    from topic_link
    group by 1, 2, 3
),

topic as (
    select
        'topic'::text                                           as source_kind,
        b.topic_transcript_link_id                              as source_id,
        b.jurisdiction_id,
        b.week_start,
        b.meeting_key,
        t.name                                                  as title,
        null::text                                              as summary,  -- #3555: no transcript passage at launch
        b.video_url                                             as source_url,
        floor(b.start_seconds)::integer                         as start_seconds,
        b.occurred_on,
        null::text                                              as body_name,
        null::text                                              as outcome,
        null::integer                                           as votes_yes,
        null::integer                                           as votes_no,
        null::integer                                           as decision_count,
        c.meeting_count,
        null::integer                                           as decision_rank,
        c.meeting_count::double precision                       as sort_score,
        null::text                                              as start_time,
        null::text                                              as location
    from topic_best as b
    inner join topic_meetings as c using (jurisdiction_id, week_start, topic_id)
    inner join {{ ref('civicsearch_topic') }} as t on t.topic_id = b.topic_id
),

-- #3555 (launch): "Coming up" lists a government's own agenda titles once each. A title that is only the body name
-- (topic_upcoming falls back to it when the agenda has no title) is no title; organization events aren't the
-- government's agenda; the matched passage is not served (for place_discussed_before it is an earlier meeting's
-- transcript, with residents' names).
upcoming_titled as (
    select
        u.*,
        -- Granicus agenda lists leak their column header into the title ("Name, City Council", "Meeting Name, ...").
        nullif(regexp_replace(regexp_replace(trim(u.title), '\s+', ' ', 'g'),
               '^(meeting name|meeting body|meetng|meeting|event|name), ', '', 'i'), '')    as clean_title,
        lower(regexp_replace(trim(u.source_url), '^https?://(www\.)?', '', 'i'))           as url_key
    from {{ ref('topic_upcoming') }} as u
    where u.jurisdiction_id is not null
      and u.item_date is not null
      and nullif(trim(u.source_url), '') is not null
      and u.item_date >= ('{{ earliest_week }}'::date + 7)
      and u.match_basis <> 'hosted_by_org'
      and nullif(trim(u.title), '') is not null
      and lower(trim(u.title)) is distinct from lower(trim(u.body_name))
),

-- One row per government, date and agenda link (the www. and bare-host copies of one AgendaCenter file, and the
-- agenda and calendar rows of one meeting, are the same item) ...
upcoming_by_link as (
    select distinct on (u.jurisdiction_id, u.item_date, u.url_key) u.*
    from upcoming_titled as u
    order by u.jurisdiction_id, u.item_date, u.url_key, (u.match_basis = 'agenda_text') desc, u.item_key
),

-- ... and per government, date and title (one meeting posted under two links).
upcoming_ranked as (
    select distinct on (u.jurisdiction_id, u.item_date, lower(u.clean_title)) u.*
    from upcoming_by_link as u
    order by u.jurisdiction_id, u.item_date, lower(u.clean_title), (u.match_basis = 'agenda_text') desc, u.item_key
),

upcoming as (
    select
        'upcoming'::text                                        as source_kind,
        u.item_key                                              as source_id,
        u.jurisdiction_id,
        (date_trunc('week', u.item_date)::date - 7)             as week_start,
        null::text                                              as meeting_key,
        u.clean_title                                           as title,
        null::text                                              as summary,
        trim(u.source_url)                                      as source_url,
        null::integer                                           as start_seconds,
        u.item_date                                             as occurred_on,
        null::text                                              as body_name,
        null::text                                              as outcome,
        null::integer                                           as votes_yes,
        null::integer                                           as votes_no,
        null::integer                                           as decision_count,
        null::integer                                           as meeting_count,
        null::integer                                           as decision_rank,
        null::double precision                                  as sort_score,
        nullif(trim(u.item_time), '')                           as start_time,
        nullif(trim(u.location), '')                            as location
    from upcoming_ranked as u
    where u.clean_title is not null
      and lower(u.clean_title) is distinct from lower(trim(u.body_name))
),

unioned as (
    select * from meeting
    union all select * from decision
    union all select * from topic
    union all select * from upcoming
)

select
    md5(source_kind || '|' || source_id || '|' || jurisdiction_id)::text    as weekly_edition_source_id,
    source_kind::text                   as source_kind,
    source_id::text                     as source_id,
    jurisdiction_id::text               as jurisdiction_id,
    week_start::date                    as week_start,
    meeting_key::text                   as meeting_key,
    title::text                         as title,
    summary::text                       as summary,
    source_url::text                    as source_url,
    start_seconds::integer              as start_seconds,
    occurred_on::date                   as occurred_on,
    body_name::text                     as body_name,
    outcome::text                       as outcome,
    votes_yes::integer                  as votes_yes,
    votes_no::integer                   as votes_no,
    decision_count::integer             as decision_count,
    meeting_count::integer              as meeting_count,
    decision_rank::integer              as decision_rank,
    sort_score::double precision        as sort_score,
    start_time::text                    as start_time,
    location::text                      as location
from unioned
