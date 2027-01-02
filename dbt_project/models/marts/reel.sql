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
    Every clip Reels can play, for GET /api/reels (#5698, #5959).

    GRAIN: one row per clip. PK: reel_id.
      kind 'decision': a row of decision_clip, unchanged. reel_id is its event_decision_id.
      kind 'topic'   : the minute of a recording where a topic is said most (int_topic_busiest_minute), after the rules of
                       int_reel_topic_clip. It is not a decision: outcome, votes and event_decision_id are null, and headline is the
                       topic's own name. topic_mentions and matched_phrases say why it is here: how often the topic is said
                       in the clip, and with which of our phrases.
      kind 'viral'   : an audited, owner-approved full-segment viral moment from curated_viral_reel_seed (15-360s).
                       Not a decision: outcome, votes and event_decision_id are null. Requires safety_approved = true
                       and clean listing/speech checks; speaker_adult_verified = false is permitted only for non-school
                       general public meetings (AGENTS.md, "Minors and students").
      kind 'side'    : one side's full statement on a decision, from curated_side_reel_seed (#6095, 15-120s). pair_id is shared by
                       the two sides; outcome and votes are the decision's, and decided_date is the day it was made. The side
                       that spoke first has the lower meeting_clip_number, so neither side always leads.
    FKs: event_meeting_id -> event_meeting (null when the recording has no meeting page), jurisdiction_id -> jurisdictions.
    The topics of all kinds are in reel_topic.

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
        null::text        as viral_category,
        null::bigint      as viral_view_count,
        null::text        as viral_source_url,
        null::date        as viral_checked_date,
        null::text        as pair_id,
        null::text        as side,
        null::text        as side_label,
        null::date        as decided_date,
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
        null::text                                as viral_category,
        null::bigint                              as viral_view_count,
        null::text                                as viral_source_url,
        null::date                                as viral_checked_date,
        null::text                                as pair_id,
        null::text                                as side,
        null::text                                as side_label,
        null::date                                as decided_date,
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

viral as (
    select
        v.reel_id::text                           as reel_id,
        'viral'::text                             as kind,
        null::text                                as event_decision_id,
        m.event_meeting_id,
        v.jurisdiction_id::text                   as jurisdiction_id,
        v.video_id::text                          as video_id,
        v.player::text                            as player,
        nullif(btrim(v.media_url), '')::text      as media_url,
        v.start_seconds::numeric(12, 3)           as window_start_seconds,
        v.start_seconds::numeric(12, 3)           as clip_start_seconds,
        v.end_seconds::numeric(12, 3)             as clip_end_seconds,
        null::numeric(12, 3)                      as discussion_end_seconds,
        v.headline::text                          as headline,
        null::text                                as outcome,
        null::integer                             as vote_yes,
        null::integer                             as vote_no,
        null::integer                             as topic_mentions,
        null::text[]                              as matched_phrases,
        v.viral_category::text                    as viral_category,
        v.viral_view_count::bigint                as viral_view_count,
        nullif(btrim(v.viral_source_url), '')::text as viral_source_url,
        v.viral_checked_date::date                as viral_checked_date,
        null::text                                as pair_id,
        null::text                                as side,
        null::text                                as side_label,
        null::date                                as decided_date,
        nullif(btrim(j.name), '')::text           as jurisdiction_name,
        j.state_code::text                        as state_code,
        j.state_name::text                        as state,
        nullif(btrim(v.body_name), '')::text      as body_name,
        v.meeting_date::date                      as meeting_date,
        row_number() over (
            partition by v.video_id order by v.start_seconds, v.reel_id
        )::integer                                as meeting_clip_number
    from {{ ref('curated_viral_reel_seed') }} as v
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = v.jurisdiction_id
    left join meeting as m on v.player = 'youtube' and m.video_id = v.video_id
    where v.safety_approved = true
      and (
          v.speaker_adult_verified = true
          or (
              coalesce(v.jurisdiction_id, '') !~* 'school'
              and coalesce(v.body_name, '') !~* 'school|board of education|board of managers'
          )
      )
      and v.end_seconds between v.start_seconds + 15 and v.start_seconds + 360
      and (coalesce(v.headline, '') || ' ' || coalesce(v.body_name, '') || ' ' || coalesce(j.name, '')) !~* {{ reel_unsafe_listing_pattern() }}
      and coalesce(v.headline, '') !~* {{ reel_unsafe_speech_pattern() }}
),

side as (
    select
        s.reel_id::text                           as reel_id,
        'side'::text                              as kind,
        null::text                                as event_decision_id,
        m.event_meeting_id,
        s.jurisdiction_id::text                   as jurisdiction_id,
        s.video_id::text                          as video_id,
        s.player::text                            as player,
        nullif(btrim(s.media_url), '')::text      as media_url,
        s.start_seconds::numeric(12, 3)           as window_start_seconds,
        s.start_seconds::numeric(12, 3)           as clip_start_seconds,
        s.end_seconds::numeric(12, 3)             as clip_end_seconds,
        null::numeric(12, 3)                      as discussion_end_seconds,
        s.headline::text                          as headline,
        nullif(btrim(s.outcome), '')::text        as outcome,
        s.vote_yes::integer                       as vote_yes,
        s.vote_no::integer                        as vote_no,
        null::integer                             as topic_mentions,
        null::text[]                              as matched_phrases,
        null::text                                as viral_category,
        null::bigint                              as viral_view_count,
        null::text                                as viral_source_url,
        null::date                                as viral_checked_date,
        s.pair_id::text                           as pair_id,
        s.side::text                              as side,
        s.side_label::text                        as side_label,
        s.decided_date::date                      as decided_date,
        nullif(btrim(j.name), '')::text           as jurisdiction_name,
        j.state_code::text                        as state_code,
        j.state_name::text                        as state,
        nullif(btrim(s.body_name), '')::text      as body_name,
        s.meeting_date::date                      as meeting_date,
        row_number() over (
            partition by s.pair_id order by s.meeting_date, s.start_seconds, s.reel_id
        )::integer                                as meeting_clip_number
    from {{ ref('curated_side_reel_seed') }} as s
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = s.jurisdiction_id
    left join meeting as m on s.player = 'youtube' and m.video_id = s.video_id
    where s.speaker_adult_verified = true
      and s.safety_approved = true
      and s.end_seconds between s.start_seconds + 15 and s.start_seconds + 120
      and (coalesce(s.headline, '') || ' ' || coalesce(s.body_name, '') || ' ' || coalesce(j.name, '')) !~* {{ reel_unsafe_listing_pattern() }}
      and coalesce(s.headline, '') !~* {{ reel_unsafe_speech_pattern() }}
),

all_clips as (
    select * from decision
    union all
    select * from topic
    union all
    select * from viral
    union all
    select * from side
)

-- A video that can't be played on other sites (#6010) plays from archive.org's copy of the same recording, at the same
-- seconds; its page and captions are still the YouTube recording's. Without a copy the clip is left out.
select
    a.reel_id, a.kind, a.event_decision_id, a.event_meeting_id, a.jurisdiction_id, a.video_id,
    case when b.video_id is null then a.player else 'file' end::text  as player,
    case when b.video_id is null then a.media_url else coalesce(b.media_url, t.media_url) end::text as media_url,
    a.window_start_seconds, a.clip_start_seconds, a.clip_end_seconds, a.discussion_end_seconds,
    a.headline, a.outcome, a.vote_yes, a.vote_no, a.topic_mentions, a.matched_phrases,
    a.viral_category, a.viral_view_count, a.viral_source_url, a.viral_checked_date,
    a.pair_id, a.side, a.side_label, a.decided_date,
    a.jurisdiction_name, a.state_code, a.state, a.body_name, a.meeting_date, a.meeting_clip_number,
    case when b.media_url is null and t.video_id is not null then t.offset_seconds else 0 end::numeric(12, 3) as media_offset_seconds
from all_clips as a
left join {{ ref('stg_youtube__embed_blocked') }} as b on a.player = 'youtube' and b.video_id = a.video_id
-- A copy that starts at another second, matched by hand for these seconds only.
left join {{ ref('youtube_archive_copy_seed') }} as t
    on t.video_id = b.video_id and a.clip_start_seconds >= t.valid_from_seconds and a.clip_end_seconds <= t.valid_to_seconds
where (b.video_id is null or coalesce(b.media_url, t.media_url) is not null)
  -- Leave out YouTube videos confirmed removed or private without deleting any recording or transcript (#5785).
  and not (
      a.player = 'youtube'
      and b.video_id is null
      and exists (select 1 from {{ ref('stg_youtube__video_gone') }} as g where g.video_id = a.video_id)
  )
