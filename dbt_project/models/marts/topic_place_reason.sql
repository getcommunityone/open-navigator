/*
    public.topic_place_reason — why residents were for or against a topic question, per place (#3566), for the topic map's
    "Why people were against / for" block. Grain: one row per (proposition_slug, place_level, place_key,
    decision_context, side, voice, reason_key).

      * place_level: national (place_key 'US'), state (place_key = state_code) or county (place_key = the county's 5-digit
        geoid: a county government by its own geoid, a city or town by jurisdiction_county_crosswalk, as the
        question-readings API places them; a government with no county has no county row).
      * decision_context (#5982): 'vote' when the meeting has a recorded vote on the topic in meeting_reading_vote
        (excluding no_vote / unclear), else 'discussion'.
      * voice: resident (speaker_check resident or unclear), applicant (applicant_or_agent: the applicant, the developer or
        someone speaking for them, shown on their own line, owner 2026-12-14), or official (speaker_group = 'official',
        shown on their own card in their public role, #5967).
      * reason_key: the reason_id, or 'other' (a reason not on the list), or 'no_reason_given' (the speaker took the side
        in that meeting and none of their tagged sides on the question gave a reason). Off-topic tags are left out.

    Counts are plain sizes for one load, never a trend (CLAUDE.md, "Trends Are Shares"): speakers = distinct (meeting,
    speaker label), so a regular commenter counts once per meeting; meetings = distinct meetings. A speaker can give two
    reasons, so reason counts can add up to more than the speakers.

    The example quote is one served evidence quote for the reason (a "First L." name where one was heard): the one with a
    name first, then by meeting and second. Covers public and official speakers' for and against sides on topic_question questions.
    The placing of each tag (levels, decision_context, voice, reason_key) is int_topic_place_reason_speaker, shared with
    topic_place_reason_person.

    #3595, the For / Against card: speakers on the same question, place, decision_context, side and voice who give the
    same listed reason are one card. moral_evaluation and cause are the card's text: the group's moral evaluation (step 3 of a frame) from
    one speaker, picked by a fixed rule with no extra model call (the speaker whose served evidence quote is shortest,
    then the shortest moral evaluation, then the side id), and that speaker's cause (step 2). card_side_id is that side.
    policy_frame_id and everyday_frame are the reason's frame (topic_question_reason). The people behind each card are
    topic_place_reason_person. Null on other and no_reason_given rows, and wherever no speaker's judgment is served.

    PK : topic_place_reason_id = md5(proposition_slug|place_level|place_key|decision_context|side|voice|reason_key)
    FK : reason_id -> topic_question_reason (null for other and no_reason_given); example_side_id, card_side_id ->
         meeting_reading_side
*/

with leveled as (
    select * from {{ ref('int_topic_place_reason_speaker') }}
),

counted as (
    select
        proposition_slug, place_level, place_key, place_state, decision_context, side, voice, reason_key,
        max(case when reason_kind = 'reason' then reason_id end) as reason_id,
        min(reason_kind) as reason_kind,
        count(distinct video_id || '|' || speaker_label) as speakers,
        count(distinct video_id) as meetings,
        max(list_version) as list_version
    from leveled
    group by 1, 2, 3, 4, 5, 6, 7, 8
),

example as (
    select * from (
        select
            l.proposition_slug, l.place_level, l.place_key, l.decision_context, l.side, l.voice, l.reason_key,
            l.meeting_reading_side_id, l.evidence_quote_served, l.speaker_display, l.video_id, l.video_url,
            l.evidence_start_seconds,
            row_number() over (
                partition by l.proposition_slug, l.place_level, l.place_key, l.decision_context, l.side, l.voice, l.reason_key
                order by (l.speaker_display is null), l.video_id, l.evidence_start_seconds nulls last, l.meeting_reading_side_id
            ) as n
        from leveled as l
        where l.evidence_quote_served is not null and l.reason_kind = 'reason'
    ) as e
    where e.n = 1
),

card as (
    select * from (
        select
            l.proposition_slug, l.place_level, l.place_key, l.decision_context, l.side, l.voice, l.reason_key,
            l.meeting_reading_side_id, l.moral_evaluation, l.cause,
            row_number() over (
                partition by l.proposition_slug, l.place_level, l.place_key, l.decision_context, l.side, l.voice, l.reason_key
                order by length(l.evidence_quote_served) nulls last, length(l.moral_evaluation), l.meeting_reading_side_id
            ) as n
        from leveled as l
        where l.moral_evaluation is not null and l.reason_kind = 'reason'
    ) as m
    where m.n = 1
)

select
    md5(c.proposition_slug || '|' || c.place_level || '|' || c.place_key || '|' || c.decision_context || '|'
        || c.side || '|' || c.voice || '|' || c.reason_key)::text as topic_place_reason_id,
    c.proposition_slug::text                                    as proposition_slug,
    c.place_level::text                                         as place_level,
    c.place_key::text                                           as place_key,
    c.place_state::text                                         as state_code,
    c.side::text                                                as side,
    c.voice::text                                               as voice,
    c.reason_key::text                                          as reason_key,
    c.reason_kind::text                                         as reason_kind,
    c.reason_id::text                                           as reason_id,
    c.speakers::integer                                         as speakers,
    c.meetings::integer                                         as meetings,
    e.meeting_reading_side_id::text                             as example_side_id,
    e.evidence_quote_served::text                               as example_quote,
    e.speaker_display::text                                     as example_speaker_display,
    e.video_id::text                                            as example_video_id,
    e.video_url::text                                           as example_video_url,
    e.evidence_start_seconds::integer                           as example_start_seconds,
    c.list_version::integer                                     as list_version,
    m.moral_evaluation::text                                    as moral_evaluation,
    m.cause::text                                               as cause,
    m.meeting_reading_side_id::text                             as card_side_id,
    r.policy_frame_id::text                                     as policy_frame_id,
    r.everyday_frame::text                                      as everyday_frame,
    c.decision_context::text                                    as decision_context
from counted as c
left join example as e
    on e.proposition_slug = c.proposition_slug and e.place_level = c.place_level and e.place_key = c.place_key
   and e.decision_context = c.decision_context and e.side = c.side and e.voice = c.voice and e.reason_key = c.reason_key
left join card as m
    on m.proposition_slug = c.proposition_slug and m.place_level = c.place_level and m.place_key = c.place_key
   and m.decision_context = c.decision_context and m.side = c.side and m.voice = c.voice and m.reason_key = c.reason_key
left join {{ ref('topic_question_reason') }} as r on r.reason_id = c.reason_id
