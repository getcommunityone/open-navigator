/*
    data_center_unit_reading (#3006): what each stretch of a meeting counts as on the data center map, after the
    rules that keep a guess off it.

    GRAIN: one row per current reading unit (bronze_meeting_reading_unit) of a meeting that is read (not a duplicate,
           school board, student event, other state's or non-meeting recording) and is not a possible minor's words.
    PK : reading_unit_id
    FK : jurisdiction_id -> jurisdictions (null when the meeting is unplaced)

    RULES
      * 0.8: a Jev answer below 0.8 is not an answer. The role is then unknown and the side unclear, never neutral.
      * Gate (seed unit_reading_gate): a unit kind's role is published only when Jev agreed with the labels on at
        least 85% of at least 5 compared units, and its side only at 85% of at least 3 with no for/against swap.
        Otherwise the role is unknown and the side unclear for that kind.
      * Public needs evidence: Jev saying "public" is not enough. The unit must also start at an introduction or a
        chair's call, or sit inside an opened comment section (public_evidence). Otherwise the role is unknown.
      * About data centers: a unit counts toward data centers only when Jev's on-topic answer is 0.8 or more.
      * A window (a passage with no speaker turns) is presence only: never a comment, a speaker, a side or a question.
      * An Open Publica summary bullet is a line of an AI summary, not a transcript: it has its own counts_as and is
        never added to the transcript's public comments.

    counts_as
      public_comment   a member of the public, with evidence, speaking about data centers (kinds comment and turn)
      summary_bullet   a comment reported in Open Publica's AI summary, about data centers
      passage          data centers came up here, but who spoke is not established (or it is an official or staff)
      not_established  not confirmed to be about data centers: counted nowhere

    Privacy (AGENTS.md): no words and no name here, only what a count needs. Open Publica stays local.

    #3025: the rules above live in topic_unit_reading, which holds every topic; this is its data center rows, under
    the names the data center pages already use.
*/

select
    u.reading_unit_id,
    u.video_id,
    u.source,
    u.state_code,
    u.state,
    u.jurisdiction_id,
    u.jurisdiction_name,
    u.county_geoid,
    u.meeting_date,
    (case when u.meeting_discussion = 'not_topic' then 'not_data_centers' else u.meeting_discussion end)::text as meeting_discussion,
    u.unit_kind,
    u.start_seconds,
    u.end_seconds,
    u.match_basis,
    u.public_evidence,
    u.is_read,
    u.role,
    u.role_basis,
    u.about_topic as about_data_centers,
    u.counts_as,
    u.side,
    u.neutral_kind,
    u.asks_question,
    u.comment_group,
    u.question_version,
    u.model,
    u.screened_at
from {{ ref('topic_unit_reading') }} as u
where u.topic_slug = 'data-centers'
