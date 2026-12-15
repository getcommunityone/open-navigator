{{ config(
    materialized='table',
    on_schema_change='fail',
    contract={'enforced': true},
    tags=['marts', 'ballot_measures', 'review']
) }}

/*
    ballot_meeting_lean_compare (#2173, from #2105): where a state's meetings and its voters point different ways on a
    topic, listed for a person to review. Gold only, never served, and nothing is corrected from it.

    Grain: one row per (state_code, topic_id, ballot_measure_result_id) where both signals exist:
      * the ballot side: a decided statewide measure linked to the topic (ballot_measure_topic_link, passed not null);
      * the meeting side: Jev's state-level public_presence readings for the topic (proposition_area_summary,
        area_level 'state'), summed over the topic's propositions. public_for / public_against are the meetings where
        only supporters / only opponents of a proposition spoke, the same counts the story's public lean uses.

    meeting_lean: 'for' or 'against' when one side has more such meetings, else 'split'; null when the state has fewer
    than 5 meetings with enough evidence on the topic (the meets_floor rule of proposition_area_summary), so a thin
    reading is never compared. publishable carries proposition_area_summary's own publish flag (false until the
    known-answer validation passes); the list does not wait for it, because it is for review.

    disagrees: the meetings lean for and the measure failed, or they lean against and it passed. This assumes a yes vote
    goes the same way as "for" on the topic's propositions, which a reviewer must check against propositions and the
    measure's wording (a repeal measure flips it). That assumption is why this is a review list and not a correction.
*/

with presence as (
    select
        s.state_code,
        s.topic_id,
        sum(s.for_only_meetings)::integer                         as public_for,
        sum(s.against_only_meetings)::integer                     as public_against,
        sum(s.meetings_enough_evidence)::integer                  as meetings_enough_evidence,
        bool_or(s.publishable)                                    as publishable,
        string_agg(distinct s.proposition_slug, ',' order by s.proposition_slug) as propositions
    from {{ ref('proposition_area_summary') }} as s
    where s.area_level = 'state'
      and s.axis = 'public_presence'
      and s.state_code is not null
      and s.topic_id is not null
    group by s.state_code, s.topic_id
),

measures as (
    select
        r.ballot_measure_result_id,
        r.state_code,
        r.state,
        r.election_year,
        r.measure_title,
        r.passed,
        r.yes_share,
        l.topic_id,
        l.matched_term
    from {{ ref('ballot_measure_topic_link') }} as l
    join {{ ref('ballot_measure_result') }} as r on r.ballot_measure_result_id = l.ballot_measure_result_id
    where r.passed is not null
),

leaned as (
    select
        p.*,
        case
            when p.meetings_enough_evidence < 5 then null
            when p.public_for > p.public_against then 'for'
            when p.public_against > p.public_for then 'against'
            else 'split'
        end as meeting_lean
    from presence as p
)

select
    m.state_code::text                                               as state_code,
    m.state::text                                                    as state,
    m.topic_id::integer                                              as topic_id,
    m.ballot_measure_result_id::text                                 as ballot_measure_result_id,
    m.election_year::integer                                         as election_year,
    m.measure_title::text                                            as measure_title,
    m.matched_term::text                                             as matched_term,
    l.propositions::text                                             as propositions,
    l.meeting_lean::text                                             as meeting_lean,
    l.public_for::integer                                            as public_for,
    l.public_against::integer                                        as public_against,
    l.meetings_enough_evidence::integer                              as meetings_enough_evidence,
    coalesce(l.publishable, false)::boolean                          as publishable,
    m.passed::boolean                                                as passed,
    m.yes_share::numeric                                             as yes_share,
    coalesce(
        (l.meeting_lean = 'for' and not m.passed) or (l.meeting_lean = 'against' and m.passed),
        false
    )::boolean                                                       as disagrees
from measures as m
join leaned as l on l.state_code = m.state_code and l.topic_id = m.topic_id
