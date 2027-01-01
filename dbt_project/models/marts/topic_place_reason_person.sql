/*
    public.topic_place_reason_person — the people behind each For / Against card (#3595). Grain: one row per
    (topic_place_reason_id, video_id, speaker_label): a speaker counts once per meeting, as topic_place_reason counts them.
    Only listed reasons (reason_kind = 'reason'); a card is a topic_place_reason row.

    The card's arrow opens this list: each person's display name, the place, their own served evidence quote and the
    second to start the video at. Of a speaker's tagged sides in the meeting, the one shown is the one with a served quote,
    the shortest quote first, then the lower rank, then the side id. person_rank orders the people in a card: the speaker
    whose judgment is the card's text first, then named speakers, then those with a quote, then by meeting and second.

    PRIVACY (AGENTS.md): speaker_display is meeting_reading_side's "First L." for a resident (null when no name was heard:
    the site says "A resident"), the applicant's side is labelled by voice, and sitting officials are named in their
    public role (#5967). quote is evidence_quote_served (word for word in the served, name-filtered turn text, no "[name]").
    moral_evaluation and cause are this speaker's own (meeting_reading_side_reason). Minors are never in
    meeting_reading_side's served speakers.

    PK : topic_place_reason_person_id = md5(topic_place_reason_id|video_id|speaker_label)
    FK : topic_place_reason_id -> topic_place_reason; meeting_reading_side_id -> meeting_reading_side
*/

with leveled as (
    select * from {{ ref('int_topic_place_reason_speaker') }}
    where reason_kind = 'reason'
),

card as (
    select topic_place_reason_id, proposition_slug, place_level, place_key, decision_context, side, voice, reason_key, card_side_id
    from {{ ref('topic_place_reason') }}
    where reason_kind = 'reason'
),

one_per_speaker as (
    select * from (
        select
            l.*,
            row_number() over (
                partition by l.proposition_slug, l.place_level, l.place_key, l.decision_context, l.side, l.voice, l.reason_key,
                             l.video_id, l.speaker_label
                order by (l.evidence_quote_served is null), length(l.evidence_quote_served), l.reason_rank,
                         l.meeting_reading_side_id
            ) as n
        from leveled as l
    ) as x
    where x.n = 1
)

select
    md5(c.topic_place_reason_id || '|' || p.video_id || '|' || p.speaker_label)::text as topic_place_reason_person_id,
    c.topic_place_reason_id::text                                   as topic_place_reason_id,
    p.meeting_reading_side_id::text                                 as meeting_reading_side_id,
    c.proposition_slug::text                                        as proposition_slug,
    c.place_level::text                                             as place_level,
    c.place_key::text                                               as place_key,
    c.side::text                                                    as side,
    c.voice::text                                                   as voice,
    row_number() over (
        partition by c.topic_place_reason_id
        order by (p.meeting_reading_side_id = c.card_side_id) desc nulls last, (p.speaker_display is null),
                 (p.evidence_quote_served is null), p.video_id, p.evidence_start_seconds nulls last,
                 p.meeting_reading_side_id
    )::integer                                                      as person_rank,
    p.speaker_display::text                                         as speaker_display,
    p.jurisdiction_name::text                                       as jurisdiction_name,
    p.state_code::text                                              as state_code,
    p.video_id::text                                                as video_id,
    p.video_url::text                                               as video_url,
    p.evidence_start_seconds::integer                               as start_seconds,
    p.evidence_quote_served::text                                   as quote,
    p.moral_evaluation::text                                        as moral_evaluation,
    p.cause::text                                                   as cause,
    c.decision_context::text                                        as decision_context,
    p.person_id::text                                               as person_id,
    p.representing_organization::text                               as representing_organization,
    p.representative_role::text                                     as representative_role,
    p.master_org_id::text                                           as master_org_id
from one_per_speaker as p
join card as c
    on c.proposition_slug = p.proposition_slug and c.place_level = p.place_level and c.place_key = p.place_key
   and c.decision_context = p.decision_context and c.side = p.side and c.voice = p.voice and c.reason_key = p.reason_key
