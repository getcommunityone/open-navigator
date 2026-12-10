/*
    topic_unit_reading (#3025, from #3006): what each stretch of a meeting counts as on a topic's map, after the
    rules that keep a guess off it. Every topic the unit builder has run for is here, data centers included.

    GRAIN: one row per current reading unit (bronze_meeting_reading_unit) of a meeting that is read (not a duplicate,
           school board, student event, other state's or non-meeting recording) and is not a possible minor's words.
    PK : reading_unit_id (a unit belongs to one topic: the same words can be a unit of two topics, with two ids)
    FK : (topic_slug, video_id) -> int_topic_reading__meeting
    FK : jurisdiction_id -> jurisdictions (null when the meeting is unplaced)

    RULES
      * 0.8: a Jev answer below 0.8 is not an answer. The role is then unknown and the side unclear, never neutral.
      * Gate (seed unit_reading_gate): a unit kind's role is published only when Jev agreed with the labels on at
        least 85% of at least 5 compared units, and its side only at 85% of at least 3 with no for/against swap.
        Otherwise the role is unknown and the side unclear for that kind.
      * Public needs evidence: Jev saying "public" is not enough. The unit must also start at an introduction or a
        chair's call, or sit inside an opened comment section (public_evidence). Otherwise the role is unknown.
      * About the topic: a unit counts toward its topic only when Jev's on-topic answer is 0.8 or more, and only
        once that answer passed the topic gate, measured apart for speech units (85% of at least 20 compared, kinds
        added up) and for windows (85% of at least 10 compared). Until then nothing of that group is established.
      * A window (a passage with no speaker turns) is presence only: never a comment, a speaker, a side or a question.
      * An Open Publica summary bullet is a line of an AI summary, not a transcript: it has its own counts_as and is
        never added to the transcript's public comments.

    counts_as
      public_comment   a member of the public, with evidence, speaking about the topic (kinds comment and turn)
      summary_bullet   a comment reported in Open Publica's AI summary, about the topic
      passage          the topic came up here, but who spoke is not established (or it is an official or staff)
      not_established  not confirmed to be about the topic: counted nowhere

    Privacy (AGENTS.md): no words and no name here, only what a count needs. Open Publica stays local.
*/

with gate as (
    -- One row per topic, unit kind, question version and model: a reading is held to the agreement measured for the very
    -- questions and model that produced it. A reworded question or a new model has no row, so it publishes nothing
    -- until it is compared with the labels.
    select
        g.topic_slug,
        g.unit_kind,
        g.question_version,
        g.model,
        (g.role_compared >= 5 and g.role_agreed::numeric / nullif(g.role_compared, 0) >= 0.85) as publish_role,
        (g.side_compared >= 3 and g.side_agreed::numeric / nullif(g.side_compared, 0) >= 0.85
            and g.side_swaps = 0)                                                               as publish_side
    from {{ ref('unit_reading_gate') }} as g
),

topic_gate as (
    -- "Is this about the topic?" is measured apart for windows and for speech units (comment, turn, op_speaker_turn,
    -- summary_bullet): a window is a passage around a keyword with no speaker, and most meetings are confirmed by one,
    -- so it has to pass on its own labels. One row per topic, question version, model and group.
    -- Speech units: 85% of at least 20 compared, added up over the kinds. Windows: 85% of at least 10 compared.
    select
        g.topic_slug,
        g.question_version,
        g.model,
        (g.unit_kind = 'window') as is_window,
        (sum(g.topic_compared) >= (case when bool_and(g.unit_kind = 'window') then 10 else 20 end)
            and sum(g.topic_agreed)::numeric / nullif(sum(g.topic_compared), 0) >= 0.85) as publish_topic
    from {{ ref('unit_reading_gate') }} as g
    group by g.topic_slug, g.question_version, g.model, (g.unit_kind = 'window')
),

unit as (
    select u.*
    from {{ ref('stg_meeting_reading__unit') }} as u
    where not u.possible_minor
),

read as (
    select
        u.reading_unit_id, u.topic_slug, m.topic_id, u.video_id, u.unit_kind, u.start_seconds, u.end_seconds, u.public_evidence, u.match_basis,
        m.source, m.state_code, m.state, m.meeting_date, m.jurisdiction_id, m.jurisdiction_name, m.county_geoid,
        m.discussion as meeting_discussion,
        (r.video_id is not null)                                   as is_read,
        r.question_version, r.model, r.screened_at,
        (case when r.who_p >= 0.8 then r.who end)                  as jev_who,
        (case when r.side_p >= 0.8 then r.side end)                as jev_side,
        (r.asks_question_p >= 0.8)                                 as jev_asks,
        (case
            when not coalesce(tg.publish_topic, false) then null
            when r.on_topic_p >= 0.8 then true
            when r.on_topic_p <= 0.2 then false
         end)                                                      as about_topic,
        coalesce(g.publish_role, false)                            as publish_role,
        coalesce(g.publish_side, false)                            as publish_side
    from unit as u
    inner join {{ ref('int_topic_reading__meeting') }} as m
        on m.topic_slug = u.topic_slug and m.video_id = u.video_id and m.status = 'read'
    left join {{ ref('stg_jev__meeting_unit_reading') }} as r
        on r.topic_slug = u.topic_slug and r.video_id = u.video_id and r.start_key = u.start_key
       and r.sent_text_sha256 = u.sent_text_sha256
    left join gate as g
        on g.topic_slug = u.topic_slug and g.unit_kind = u.unit_kind and g.question_version = r.question_version and g.model = r.model
    left join topic_gate as tg
        on tg.topic_slug = u.topic_slug and tg.question_version = r.question_version and tg.model = r.model
       and tg.is_window = (u.unit_kind = 'window')
),

ruled as (
    select
        x.*,
        (case
            when x.unit_kind in ('window', 'summary_bullet') then 'unknown'
            when not x.publish_role or x.jev_who is null then 'unknown'
            when x.jev_who = 'public' and x.public_evidence = 'none' then 'unknown'
            when x.jev_who = 'several_speakers' then 'unknown'
            else x.jev_who
         end) as role,
        (case
            when x.unit_kind = 'window' then 'presence_only'
            when x.unit_kind = 'summary_bullet' then 'summary_line'
            when not x.is_read then 'not_read'
            when not x.publish_role then 'kind_below_gate'
            when x.jev_who is null then 'answer_below_0_8'
            when x.jev_who = 'public' and x.public_evidence = 'none' then 'no_public_evidence'
            when x.jev_who = 'several_speakers' then 'several_speakers'
            else 'jev_and_evidence'
         end) as role_basis
    from read as x
),

counted as (
    select
        y.*,
        (case
            when y.about_topic is not true then 'not_established'
            when y.unit_kind = 'summary_bullet' then 'summary_bullet'
            when y.role = 'public' then 'public_comment'
            else 'passage'
         end) as counts_as
    from ruled as y
),

sided as (
    select
        z.*,
        (case
            when z.counts_as not in ('public_comment', 'summary_bullet') then null
            when not z.publish_side or z.jev_side is null or z.jev_side = 'off_topic' then 'unclear'
            when z.jev_side in ('for', 'against') then z.jev_side
            else 'neutral'
         end) as side,
        (z.counts_as = 'public_comment' and coalesce(z.jev_asks, false)) as asks_question
    from counted as z
)

select
    s.reading_unit_id::text            as reading_unit_id,
    s.topic_slug::text                 as topic_slug,
    s.topic_id::integer                as topic_id,
    s.video_id::text                   as video_id,
    s.source::text                     as source,
    s.state_code::text                 as state_code,
    s.state::text                      as state,
    s.jurisdiction_id::text            as jurisdiction_id,
    s.jurisdiction_name::text          as jurisdiction_name,
    s.county_geoid::text               as county_geoid,
    s.meeting_date::date               as meeting_date,
    s.meeting_discussion::text         as meeting_discussion,
    s.unit_kind::text                  as unit_kind,
    s.start_seconds::numeric(10, 3)    as start_seconds,
    s.end_seconds::numeric(10, 3)      as end_seconds,
    s.match_basis::text                as match_basis,
    s.public_evidence::text            as public_evidence,
    s.is_read::boolean                 as is_read,
    s.role::text                       as role,
    s.role_basis::text                 as role_basis,
    s.about_topic::boolean             as about_topic,
    s.counts_as::text                  as counts_as,
    s.side::text                       as side,
    (case when s.side = 'neutral' then s.jev_side end)::text as neutral_kind,
    s.asks_question::boolean           as asks_question,
    -- One group per public comment, so a place's groups add up: a side taken comes first, then a question.
    (case
        when s.counts_as <> 'public_comment' then null
        when s.side in ('for', 'against') then s.side
        when s.asks_question then 'asked_question'
        else s.side
     end)::text                        as comment_group,
    s.question_version::text           as question_version,
    s.model::text                      as model,
    s.screened_at                      as screened_at
from sided as s
