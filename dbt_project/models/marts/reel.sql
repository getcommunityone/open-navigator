{%- set safe_pred = "((coalesce(headline, '') || ' ' || coalesce(body_name, '') || ' ' || coalesce(jurisdiction_name, '') || ' ' || coalesce(outcome, '')) !~* " ~ reel_unsafe_listing_pattern() ~ ")" -%}
{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'serving', 'clips', 'reels'],
        contract={'enforced': true},
        indexes=[
            {'columns': ['event_meeting_id']},
            {'columns': ['video_id']}
        ],
        post_hook=[
            "create index on {{ this }} (meeting_clip_number, meeting_date desc nulls last, reel_id)",
            "create index on {{ this }} (kind, meeting_clip_number, meeting_date desc nulls last, reel_id)",
            "create index on {{ this }} (jurisdiction_id, meeting_date desc nulls last, reel_id)",
            "create index on {{ this }} (state_code, meeting_date desc nulls last, meeting_clip_number, reel_id)",
            "create index on {{ this }} (kind, meeting_clip_number, meeting_date desc nulls last, reel_id) where " ~ safe_pred,
            "create index on {{ this }} ((kind <> 'decision'), meeting_clip_number, meeting_date desc nulls last, reel_id) where " ~ safe_pred,
            "create index on {{ this }} (kind, meeting_date desc nulls last, jurisdiction_name, state_code) include (state, jurisdiction_id, video_id, event_meeting_id) where " ~ safe_pred,
            "create index on {{ this }} (event_decision_id, meeting_date) where event_decision_id is not null and " ~ safe_pred,
            "create index on {{ this }} (kind, reel_id) include (headline, jurisdiction_name, body_name, state, state_code, event_decision_id) where " ~ safe_pred,
            "create index on {{ this }} (reel_id, kind) where " ~ safe_pred,
            "create index on {{ this }} (meeting_date desc nulls last, meeting_clip_number, reel_id) where " ~ safe_pred,
            "analyze {{ this }}"
        ]
    )
}}

/*
    Every clip Reels can play, for GET /api/reels (#5698).

    GRAIN: one row per clip. PK: reel_id.
      kind 'decision': a row of decision_clip, unchanged. reel_id is its event_decision_id.
      kind 'topic'   : the minute of a recording where a topic is said most (int_topic_busiest_minute), after the rules of
                       int_reel_topic_clip. It is not a decision: outcome, votes and event_decision_id are null, and headline is the
                       topic's own name. topic_mentions and matched_phrases say why it is here: how often the topic is said
                       in the clip, and with which of our phrases.
    FKs: event_meeting_id -> event_meeting (null when the recording has no meeting page), jurisdiction_id -> jurisdictions.
    The topics of both kinds are in reel_topic.

    meeting_clip_number numbers a recording's clips, so a feed ordered by it first shows one clip from each meeting:
    decisions in playing order (as in decision_clip), then its topic clips from the one that says its topic most.
    Every clip of a recording has the same meeting_date: the meeting page's, and the topic link's where there is no page.
*/

with decision as (
    select
        event_decision_id as reel_id,
        'decision'::text  as kind,
        event_decision_id, event_meeting_id, jurisdiction_id, video_id,
        'youtube'::text   as player,
        null::text        as media_url,
        window_start_seconds, clip_start_seconds, clip_end_seconds, discussion_end_seconds,
        headline, outcome, vote_yes, vote_no,
        null::integer     as topic_mentions,
        null::text[]      as matched_phrases,
        jurisdiction_name, state_code, state, body_name, meeting_date, meeting_clip_number
    from {{ ref('decision_clip') }}
),

-- the page of the recording; where two readings share it, the older one, as decision_clip keeps the lowest id
meeting as (
    select distinct on (video_id) video_id, event_meeting_id, {{ safe_iso_date('meeting_date') }} as meeting_date
    from {{ ref('event_meeting') }}
    where video_id is not null
    order by video_id, event_meeting_id
),

decided as (
    select video_id, max(meeting_clip_number) as n_clips, max(meeting_date) as meeting_date
    from decision
    group by video_id
),

topic as (
    select
        c.reel_id,
        'topic'::text                             as kind,
        null::text                                as event_decision_id,
        m.event_meeting_id,
        c.jurisdiction_id,
        c.video_id,
        c.player,
        c.media_url,
        c.start_seconds                           as window_start_seconds,
        c.start_seconds                           as clip_start_seconds,
        c.end_seconds                             as clip_end_seconds,
        null::numeric(12, 3)                      as discussion_end_seconds,
        t.name::text                              as headline,
        null::text                                as outcome,
        null::integer                             as vote_yes,
        null::integer                             as vote_no,
        c.n_mentions                              as topic_mentions,
        c.matched_phrases,
        nullif(btrim(j.name), '')::text           as jurisdiction_name,
        j.state_code::text                        as state_code,
        j.state_name::text                        as state,
        c.body_name,
        coalesce(d.meeting_date, m.meeting_date, c.meeting_date) as meeting_date,
        (coalesce(d.n_clips, 0) + row_number() over (
            partition by c.video_id order by c.n_mentions desc, c.start_seconds, c.reel_id
        ))::integer                               as meeting_clip_number
    from {{ ref('int_reel_topic_clip') }} as c
    inner join {{ ref('civicsearch_topic') }} as t on t.topic_id = c.topic_id
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = c.jurisdiction_id
    left join meeting as m on c.player = 'youtube' and m.video_id = c.video_id
    left join decided as d on d.video_id = c.video_id
    where c.is_clip
),

all_clips as (
    select * from decision
    union all
    select * from topic
)

select a.*
from all_clips as a
-- Leave out YouTube videos confirmed removed or private without deleting any recording or transcript (#5785).
where not (
    a.player = 'youtube'
    and exists (select 1 from {{ ref('stg_youtube__video_gone') }} as g where g.video_id = a.video_id)
)
