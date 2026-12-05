/*
    Jev's v4 reading of one proposition in one item episode of a meeting, per axis (#1794, epic #1788). Grain: one row
    per (video_id, episode_no, proposition_slug, axis) under the proposition's current question version, for a meeting
    that topic_transcript_link ties to the proposition's topic (the same link the v1 topic_meeting_lean reads).

    The labels are Jev's (a classifier's): probabilities only, an AI reading of the transcript, never a count of
    speakers and never tied to a person (AGENTS.md, Privacy). regime says how the public axes were read:
    sides_heard (speaker turns not separable) or turn_balance. enough_evidence = the episode passed the coverage gate
    and the label is not unclear: the denominator of proposition_place_summary.

    Empty until the v4 screener has run (stg_jev__transcript_proposition builds empty).
*/

with screen as (
    select *
    from {{ ref('stg_jev__transcript_proposition') }}
    where is_current_question_version
),

link as (
    select topic_id, video_id, state_code, state, jurisdiction_name, event_date
    from {{ ref('topic_transcript_link') }}
),

video as (
    select distinct on (video_id) video_id, nullif(trim(jurisdiction_id), '') as jurisdiction_id
    from {{ ref('event_youtube_with_jurisdiction') }}
    order by video_id
),

known_jurisdictions as (
    select jurisdiction_id from {{ ref('jurisdictions') }}
)

select
    md5(s.video_id || '|' || s.episode_no::text || '|' || s.proposition_slug || '|' || s.axis)::text
                                                                           as proposition_meeting_reading_id,
    s.video_id::text                                                       as video_id,
    s.episode_no::integer                                                  as episode_no,
    s.proposition_slug::text                                               as proposition_slug,
    s.topic_id::integer                                                    as topic_id,
    s.axis::text                                                           as axis,
    l.state_code::text                                                     as state_code,
    l.state::text                                                          as state,
    j.jurisdiction_id::text                                                as jurisdiction_id,
    l.jurisdiction_name::text                                              as jurisdiction_name,
    (case when l.event_date > current_date then null else l.event_date end)::date as meeting_date,
    s.label::text                                                          as label,
    round(s.label_p, 4)::numeric                                           as label_p,
    s.probabilities::jsonb                                                 as probabilities,
    s.regime::text                                                         as regime,
    s.coverage_ok::boolean                                                 as coverage_ok,
    (s.coverage_ok and s.label <> 'unclear')::boolean                      as enough_evidence,
    s.decision_id::text                                                    as decision_id,
    s.question_version::text                                               as question_version,
    s.model::text                                                          as model,
    s.screened_at::timestamptz                                             as screened_at
from screen as s
inner join link as l on l.topic_id = s.topic_id and l.video_id = s.video_id
left join video as v on v.video_id = s.video_id
left join known_jurisdictions as j on j.jurisdiction_id = v.jurisdiction_id
