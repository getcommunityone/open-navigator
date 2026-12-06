/*
    Per-place counts of Jev's v4 proposition readings, with the publish flag (#1794, epic #1788; design
    jev-topic-positions-design.md sections 1.7 and 3). Grain: one row per (jurisdiction, proposition, axis) with at
    least one reading in a meeting recorded for that government.

    Denominators (design 3.8, always shown together):
      meetings_tagged           meetings topic_transcript_link ties to the proposition's topic in this place;
      meetings_read             of those, meetings with at least one reading on this proposition and axis;
      meetings_enough_evidence  of those, meetings with at least one episode that passed the coverage gate and whose
                                label is not unclear (proposition_meeting_reading.enough_evidence).
    Counts are meetings, never speakers. for_only / against_only / both_heard roll the episodes of one meeting up the
    way the labels are defined (a for side and an against side in the same meeting is both_heard); they are 0 for the
    axes whose labels have no sides (outcome, public_balance). label_counts holds, per label, the meetings with at
    least one enough-evidence episode read that way (a meeting can appear under several labels, e.g. outcomes
    continued then adopted). sides_heard_meetings / turn_balance_meetings split the enough-evidence meetings by regime
    (public axes only), because a card and an aggregate always name the regime (design 1.2).

    publishable (design section 3): meets_floor AND validation_passed.
      meets_floor        live: at least 5 meetings with enough evidence in this place (3.7). Below it the page shows
                         meeting cards, not a summary or a colour.
      validation_passed  the #1792 harness result for this (proposition, axis) on its current wording
                         (stg_jev__proposition_validation, #1985): written passages at least 90% with at most 1
                         directional label among 20 or more negatives, and consistency at least 95%. No result, or a
                         result for older wording, is false. The thresholds live in the harness, not here. The
                         recorded-outcome and recorded-tally checks from minutes (#1793) are not part of it yet.

    Every reading is an AI reading of the transcript, never tied to a person (AGENTS.md, Privacy).
*/

with readings_all as (
    select *
    from {{ ref('proposition_meeting_reading') }}
    where jurisdiction_id is not null
),

-- #1983: a balance reading means something only where the public spoke. Keep a public_balance row only when the same
-- (video, item, proposition) has a public_presence reading of for_only, against_only or both_heard; the pilot sample had
-- 1,329 "about_even" balance rows where nobody spoke. Dropped rows leave the counts and the denominators alike.
public_spoke as (
    select distinct video_id, episode_no, proposition_slug
    from readings_all
    where axis = 'public_presence' and label in ('for_only', 'against_only', 'both_heard')
),

readings as (
    select r.*
    from readings_all as r
    where r.axis <> 'public_balance'
       or exists (
           select 1 from public_spoke as s
           where s.video_id = r.video_id and s.episode_no = r.episode_no and s.proposition_slug = r.proposition_slug
       )
),

-- One row per (place, proposition, axis, meeting).
meeting_axis as (
    select
        jurisdiction_id,
        topic_id,
        proposition_slug,
        axis,
        video_id,
        bool_or(enough_evidence)                                                                     as enough_evidence,
        bool_or(enough_evidence and label in ('for_only', 'both_heard'))                             as has_for,
        bool_or(enough_evidence and label in ('against_only', 'both_heard'))                         as has_against,
        bool_or(enough_evidence and regime = 'sides_heard')                                          as is_sides_heard,
        bool_or(enough_evidence and regime = 'turn_balance')                                         as is_turn_balance
    from readings
    group by 1, 2, 3, 4, 5
),

label_meetings as (
    select
        jurisdiction_id, proposition_slug, axis, label,
        count(distinct video_id) as meetings
    from readings
    where enough_evidence
    group by 1, 2, 3, 4
),

label_json as (
    select
        jurisdiction_id, proposition_slug, axis,
        jsonb_object_agg(label, meetings) as label_counts
    from label_meetings
    group by 1, 2, 3
),

counts as (
    select
        jurisdiction_id,
        topic_id,
        proposition_slug,
        axis,
        count(*)::integer                                                                            as meetings_read,
        (count(*) filter (where enough_evidence))::integer                                           as meetings_enough_evidence,
        (count(*) filter (where enough_evidence and has_for and not has_against))::integer           as for_only_meetings,
        (count(*) filter (where enough_evidence and has_against and not has_for))::integer           as against_only_meetings,
        (count(*) filter (where enough_evidence and has_for and has_against))::integer               as both_heard_meetings,
        (count(*) filter (where is_sides_heard))::integer                                            as sides_heard_meetings,
        (count(*) filter (where is_turn_balance))::integer                                           as turn_balance_meetings
    from meeting_axis
    group by 1, 2, 3, 4
),

tagged as (
    select
        j.jurisdiction_id,
        l.topic_id,
        count(distinct l.video_id)::integer as meetings_tagged
    from {{ ref('topic_transcript_link') }} as l
    inner join (
        select distinct on (video_id) video_id, nullif(trim(jurisdiction_id), '') as jurisdiction_id
        from {{ ref('event_youtube_with_jurisdiction') }}
        order by video_id
    ) as v on v.video_id = l.video_id
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = v.jurisdiction_id
    group by 1, 2
),

place as (
    select distinct on (jurisdiction_id) jurisdiction_id, state_code, state, jurisdiction_name
    from readings
    order by jurisdiction_id
),

flagged as (
select
    md5(c.jurisdiction_id || '|' || c.proposition_slug || '|' || c.axis)::text  as proposition_place_summary_id,
    c.jurisdiction_id::text                                                    as jurisdiction_id,
    p.state_code::text                                                         as state_code,
    p.state::text                                                              as state,
    p.jurisdiction_name::text                                                  as jurisdiction_name,
    c.topic_id::integer                                                        as topic_id,
    c.proposition_slug::text                                                   as proposition_slug,
    c.axis::text                                                               as axis,
    coalesce(t.meetings_tagged, 0)::integer                                                 as meetings_tagged,
    c.meetings_read::integer                                                   as meetings_read,
    c.meetings_enough_evidence::integer                                        as meetings_enough_evidence,
    c.for_only_meetings::integer                                               as for_only_meetings,
    c.against_only_meetings::integer                                           as against_only_meetings,
    c.both_heard_meetings::integer                                             as both_heard_meetings,
    c.sides_heard_meetings::integer                                            as sides_heard_meetings,
    c.turn_balance_meetings::integer                                           as turn_balance_meetings,
    coalesce(lj.label_counts, '{}'::jsonb)::jsonb                              as label_counts,
    (c.meetings_enough_evidence >= 5)::boolean                                 as meets_floor,
    coalesce(v.validation_passed, false)::boolean                              as validation_passed
from counts as c
inner join place as p on p.jurisdiction_id = c.jurisdiction_id
left join tagged as t on t.jurisdiction_id = c.jurisdiction_id and t.topic_id = c.topic_id
left join label_json as lj
    on lj.jurisdiction_id = c.jurisdiction_id and lj.proposition_slug = c.proposition_slug and lj.axis = c.axis
left join (select distinct proposition_slug, question_version from {{ ref('proposition_meeting_reading') }}) as rv
    on rv.proposition_slug = c.proposition_slug
-- Validation for the wording the readings were made under (#2111), not whichever wording was checked last.
left join {{ ref('stg_jev__proposition_validation') }} as v
    on v.proposition_slug = c.proposition_slug and v.axis = c.axis and v.question_version = rv.question_version
)

select
    f.proposition_place_summary_id, f.jurisdiction_id, f.state_code, f.state, f.jurisdiction_name, f.topic_id,
    f.proposition_slug, f.axis, f.meetings_tagged, f.meetings_read, f.meetings_enough_evidence,
    f.for_only_meetings, f.against_only_meetings, f.both_heard_meetings, f.sides_heard_meetings,
    f.turn_balance_meetings, f.label_counts, f.meets_floor, f.validation_passed,
    (f.meets_floor and f.validation_passed)::boolean as publishable
from flagged as f
