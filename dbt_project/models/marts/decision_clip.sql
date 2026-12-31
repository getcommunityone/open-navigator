{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'serving', 'decisions', 'clips'],
        contract={'enforced': true},
        indexes=[
            {'columns': ['event_meeting_id']},
            {'columns': ['video_id']}
        ],
        post_hook=[
            "create index on {{ this }} (meeting_clip_number, meeting_date desc nulls last, event_decision_id)",
            "create index on {{ this }} (jurisdiction_id, meeting_date desc nulls last, event_decision_id)"
        ]
    )
}}

/*
    A playable clip per decision, for GET /api/reels (#5432).

    GRAIN: one row per moment of a YouTube recording (video_id, window_start_seconds) that starts a discussion window
    of at least 15 seconds (stg_decision_media_anchor, #559). Where several decisions share that moment, the one with
    the lowest event_decision_id is kept.

    clip_start_seconds is where the page starts playing. It is the window's start in every row today: moving a start to
    the caption that names the item was read against 30 clips and was right in 20, short of the 27 asked for (#5591).
    clip_end_seconds is where the page stops playing: the window's end, at most 60 seconds after clip_start_seconds.
    discussion_end_seconds is how far the page may play on past clip_end_seconds, to hear the discussion out (#5949): the
    window's end, but never into a held-out moment, and never past the start of the recording's next clip. It is never
    before clip_end_seconds, and null where the window is over two hours, which is a misread and not a discussion.
    meeting_clip_number numbers a meeting's clips in playing order, so a feed ordered by it first shows one clip
    from each meeting.

    outcome is the record's own word and vote_yes / vote_no its tally, copied from event_decision. A count that is not
    a whole non-negative number is null, never 0. Nothing is derived from them.
    PK   : event_decision_id. FKs: event_meeting_id -> event_meeting, jurisdiction_id -> jurisdictions.
    The key into event_decision is a relationships test: that table is partitioned, with a composite primary key.

    Held out (AGENTS.md, "Minors and students" and "Content safety"):
      - school meetings: a school word in the government's or body's name (the Reels page's rule), a school board
        recording (int_school_board_recording), body type school_board, meeting type School Board, a school district;
      - recordings that show students at an event (student_event_video);
      - recordings that are not a meeting of a public body (int_not_a_meeting_recording);
      - a moment that may show a young person: the headline, outcome or statement of any decision starting there has a youth word
        (decision_clip_youth_pattern). If we can't tell, the clip is left out;
      - a start we can't trust (#5591): after its last timed caption (int_recording_last_caption), or, where we
        hold no timed captions, more than 12 hours in.
    The word patterns live in macros/decision_clip_minor_filters.sql, which the singular test reads too.

    Jurisdiction and state come from the exact meeting-to-jurisdiction link (event_meeting_jurisdiction), which fills
    most meetings whose event_meeting row names no government; event_meeting is the fallback.
*/

with anchor as (
    select analysis_id, decision_id, window_start_seconds, window_end_seconds, window_start_seconds as clip_start_seconds
    from {{ ref('stg_decision_media_anchor') }}
    where window_end_seconds - window_start_seconds >= 15
),

clip as (
    select
        d.event_decision_id::text                                        as event_decision_id,
        m.event_meeting_id,
        j.jurisdiction_id::text                                          as jurisdiction_id,
        m.video_id::text                                                 as video_id,
        a.window_start_seconds,
        a.window_end_seconds,
        a.clip_start_seconds,
        btrim(d.headline)                                                as headline,
        nullif(btrim(d.outcome), '')                                     as outcome,
        {{ safe_nonnegative_integer("d.vote_tally ->> 'yes'") }}         as vote_yes,
        {{ safe_nonnegative_integer("d.vote_tally ->> 'no'") }}          as vote_no,
        coalesce(nullif(btrim(j.name), ''), nullif(btrim(m.jurisdiction_name), ''))::text as jurisdiction_name,
        coalesce(j.state_code, m.state_code)::text                       as state_code,
        coalesce(j.state_name, m.state)::text                            as state,
        nullif(btrim(m.body_name), '')                                   as body_name,
        {{ safe_iso_date('m.meeting_date') }}                            as meeting_date,
        m.jurisdiction_name                                              as meeting_jurisdiction_name,
        m.jurisdiction_type                                              as meeting_jurisdiction_type,
        j.jurisdiction_type                                              as linked_jurisdiction_type
    from anchor as a
    inner join {{ ref('event_decision') }} as d
        on d.analysis_id = a.analysis_id and d.decision_id = a.decision_id
    inner join {{ ref('event_meeting') }} as m
        on m.event_meeting_id = a.analysis_id
    left join {{ ref('event_meeting_jurisdiction') }} as mj
        on mj.event_meeting_id = m.event_meeting_id
    left join {{ ref('jurisdictions') }} as j
        on j.jurisdiction_id = mj.jurisdiction_id
    where m.video_id ~ '^[A-Za-z0-9_-]{11}$'
      and nullif(btrim(d.headline), '') is not null
),

held_video as (
    select video_id from {{ ref('int_school_board_recording') }}
    union
    select video_id from {{ ref('meeting_body_type') }} where body_type = 'school_board'
    union
    select video_id from {{ ref('student_event_video') }}
    union
    select video_id from {{ ref('int_not_a_meeting_recording') }}
),

held_meeting as (
    select event_meeting_id from {{ ref('event_meeting_type') }} where meeting_type ilike '%school%'
),

held_moment as (
    select m.video_id::text as video_id, a.window_start_seconds, a.window_end_seconds
    from {{ ref('stg_decision_media_anchor') }} as a
    inner join {{ ref('event_decision') }} as d
        on d.analysis_id = a.analysis_id and d.decision_id = a.decision_id
    inner join {{ ref('event_meeting') }} as m
        on m.event_meeting_id = a.analysis_id
    where concat_ws(' ', d.headline, d.outcome, d.decision_statement) ~* {{ decision_clip_youth_pattern() }}
),

allowed as (
    select c.*
    from clip as c
    left join {{ ref('int_recording_last_caption') }} as lc on lc.video_id = c.video_id
    where c.clip_start_seconds <= coalesce(lc.last_caption_seconds, 12 * 3600)
      and concat_ws(' ', c.jurisdiction_name, c.meeting_jurisdiction_name, c.body_name)
            !~* {{ decision_clip_school_name_pattern() }}
      and concat_ws(' ', c.meeting_jurisdiction_type, c.linked_jurisdiction_type) !~* 'school'
      and not exists (select 1 from held_video as v where v.video_id = c.video_id)
      and not exists (select 1 from held_meeting as h where h.event_meeting_id = c.event_meeting_id)
      and not exists (
          select 1 from held_moment as y
          where y.video_id = c.video_id and y.window_start_seconds = c.window_start_seconds
      )
),

moment as (
    select distinct on (video_id, window_start_seconds) *
    from allowed
    order by video_id, window_start_seconds, event_decision_id
),

timed as (
    select
        *,
        least(window_end_seconds, clip_start_seconds + 60)               as clip_end_seconds,
        lead(clip_start_seconds) over (partition by video_id order by window_start_seconds) as next_clip_start_seconds
    from moment
)

select
    event_decision_id,
    event_meeting_id,
    jurisdiction_id,
    video_id,
    window_start_seconds,
    window_end_seconds,
    clip_start_seconds::numeric(12, 3)                                   as clip_start_seconds,
    clip_end_seconds::numeric(12, 3)                                     as clip_end_seconds,
    case when window_end_seconds - clip_start_seconds <= 7200 then greatest(
        clip_end_seconds,
        least(
            window_end_seconds,
            next_clip_start_seconds,
            -- The first held-out moment not over when the clip's own minute is. One already under way stops the clip there.
            (
                select min(y.window_start_seconds) from held_moment as y
                where y.video_id = t.video_id and y.window_start_seconds < t.window_end_seconds
                  and greatest(y.window_end_seconds, y.window_start_seconds + 60) > t.clip_end_seconds
            )
        )
    ) end::numeric(12, 3)                                                as discussion_end_seconds,
    headline,
    outcome,
    vote_yes,
    vote_no,
    jurisdiction_name,
    state_code,
    state,
    body_name,
    meeting_date,
    row_number() over (
        partition by event_meeting_id order by window_start_seconds, event_decision_id
    )::integer                                                          as meeting_clip_number
from timed as t
