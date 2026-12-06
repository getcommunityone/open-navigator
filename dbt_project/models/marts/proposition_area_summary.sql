/*
    Jev's v4 proposition readings rolled up to county, state and the nation (#1988, epic #1788; design
    jev-topic-positions-design.md sections 1.7, 3.1, 3.7, 3.8). Grain: one row per (area_level, area_id,
    proposition_slug, axis), area_level in ('county', 'state', 'nation'); area_id is the 5-digit county geoid, the
    state code, or 'US'. Same counts, denominators and publish rule as proposition_place_summary.

    Meetings are counted DISTINCT by video_id at every level, so a meeting is one meeting in its county, its state and
    the nation, however many readings or episodes it carries.

    County placement (no guessing): a county government is placed by its own geoid; a city or town by
    jurisdiction_county_crosswalk (point-in-polygon county_fips, served). School districts, and cities or towns the
    crosswalk lacks, have no county, so their meetings are left out of the county rows. They still count at state and
    nation level. How many are unplaced per state: see "Unplaced at county level" in the design doc, section 3.1.

    Balance gating (#1983): a public_balance reading counts only where the same (video_id, episode_no,
    proposition_slug) has a public_presence reading of for_only, against_only or both_heard. A balance reading with no
    such presence (the public did not speak, or the presence reading is missing) is dropped before counting, so it
    adds to no denominator either. proposition_place_summary does not do this yet (#1983 follow-up).

    publishable = meets_floor AND validation_passed. meets_floor is live (at least 5 meetings with enough evidence IN
    THE AREA, 3.7). validation_passed comes from stg_jev__proposition_validation (#1985), as in proposition_place_summary: false until the known-answer
    harness (#1792, #1793, #1986) produces the pass-bar results. No threshold is invented here.

    Every reading is an AI reading of the transcript, never tied to a person (AGENTS.md, Privacy).
*/

with raw_readings as (
    select *
    from {{ ref('proposition_meeting_reading') }}
    where jurisdiction_id is not null
),

presence as (
    select distinct video_id, episode_no, proposition_slug
    from raw_readings
    where axis = 'public_presence' and label in ('for_only', 'against_only', 'both_heard')
),

-- Balance readings count only where the public spoke (#1983).
readings as (
    select r.*
    from raw_readings as r
    where r.axis <> 'public_balance'
       or exists (
            select 1 from presence as p
            where p.video_id = r.video_id and p.episode_no = r.episode_no and p.proposition_slug = r.proposition_slug
       )
),

place_map as (
    select
        j.jurisdiction_id,
        j.state_code,
        j.state_name as state,
        case when j.jurisdiction_type = 'county' then j.geoid else x.county_fips end as county_id,
        case when j.jurisdiction_type = 'county' then j.name else x.county_name end  as county_name
    from {{ ref('jurisdictions') }} as j
    left join {{ ref('jurisdiction_county_crosswalk') }} as x
        on x.geoid = j.geoid and j.jurisdiction_type in ('city', 'town')
),

-- One row per reading per area it belongs to.
scoped as (
    select 'county'::text as area_level, m.county_id::text as area_id, m.county_name::text as area_name,
           m.state_code as area_state_code, m.state as area_state, r.*
    from readings as r join place_map as m on m.jurisdiction_id = r.jurisdiction_id
    where m.county_id is not null
    union all
    select 'state', m.state_code::text, m.state::text, m.state_code, m.state, r.*
    from readings as r join place_map as m on m.jurisdiction_id = r.jurisdiction_id
    where m.state_code is not null
    union all
    select 'nation', 'US', 'United States', null::text, null::text, r.*
    from readings as r
),

meeting_axis as (
    select
        area_level, area_id, topic_id, proposition_slug, axis, video_id,
        bool_or(enough_evidence)                                                  as enough_evidence,
        bool_or(enough_evidence and label in ('for_only', 'both_heard'))          as has_for,
        bool_or(enough_evidence and label in ('against_only', 'both_heard'))      as has_against,
        bool_or(enough_evidence and regime = 'sides_heard')                       as is_sides_heard,
        bool_or(enough_evidence and regime = 'turn_balance')                      as is_turn_balance
    from scoped
    group by 1, 2, 3, 4, 5, 6
),

label_meetings as (
    select area_level, area_id, proposition_slug, axis, label, count(distinct video_id) as meetings
    from scoped
    where enough_evidence
    group by 1, 2, 3, 4, 5
),

label_json as (
    select area_level, area_id, proposition_slug, axis, jsonb_object_agg(label, meetings) as label_counts
    from label_meetings
    group by 1, 2, 3, 4
),

counts as (
    select
        area_level, area_id, topic_id, proposition_slug, axis,
        count(*)::integer                                                                  as meetings_read,
        (count(*) filter (where enough_evidence))::integer                                 as meetings_enough_evidence,
        (count(*) filter (where enough_evidence and has_for and not has_against))::integer as for_only_meetings,
        (count(*) filter (where enough_evidence and has_against and not has_for))::integer as against_only_meetings,
        (count(*) filter (where enough_evidence and has_for and has_against))::integer     as both_heard_meetings,
        (count(*) filter (where is_sides_heard))::integer                                  as sides_heard_meetings,
        (count(*) filter (where is_turn_balance))::integer                                 as turn_balance_meetings
    from meeting_axis
    group by 1, 2, 3, 4, 5
),

area_names as (
    select distinct on (area_level, area_id) area_level, area_id, area_name, area_state_code as state_code, area_state as state
    from scoped
    order by area_level, area_id, area_name
),

tagged_meetings as (
    select l.topic_id, l.video_id, m.state_code, m.county_id
    from {{ ref('topic_transcript_link') }} as l
    join {{ ref('meeting_video_jurisdiction') }} as v on v.video_id = l.video_id
    join place_map as m on m.jurisdiction_id = v.jurisdiction_id
),

tagged as (
    select 'county'::text as area_level, county_id::text as area_id, topic_id,
           count(distinct video_id)::integer as meetings_tagged
    from tagged_meetings where county_id is not null group by 1, 2, 3
    union all
    select 'state', state_code::text, topic_id, count(distinct video_id)::integer
    from tagged_meetings where state_code is not null group by 1, 2, 3
    union all
    select 'nation', 'US', topic_id, count(distinct video_id)::integer
    from tagged_meetings group by 1, 2, 3
),

flagged as (
    select
        md5(c.area_level || '|' || c.area_id || '|' || c.proposition_slug || '|' || c.axis)::text
                                                                             as proposition_area_summary_id,
        c.area_level::text                                                   as area_level,
        c.area_id::text                                                      as area_id,
        n.area_name::text                                                    as area_name,
        n.state_code::text                                                   as state_code,
        n.state::text                                                        as state,
        c.topic_id::integer                                                  as topic_id,
        c.proposition_slug::text                                             as proposition_slug,
        c.axis::text                                                         as axis,
        coalesce(t.meetings_tagged, 0)::integer                              as meetings_tagged,
        c.meetings_read::integer                                             as meetings_read,
        c.meetings_enough_evidence::integer                                  as meetings_enough_evidence,
        c.for_only_meetings::integer                                         as for_only_meetings,
        c.against_only_meetings::integer                                     as against_only_meetings,
        c.both_heard_meetings::integer                                       as both_heard_meetings,
        c.sides_heard_meetings::integer                                      as sides_heard_meetings,
        c.turn_balance_meetings::integer                                     as turn_balance_meetings,
        coalesce(lj.label_counts, '{}'::jsonb)::jsonb                        as label_counts,
        (c.meetings_enough_evidence >= 5)::boolean                           as meets_floor,
        coalesce(v.validation_passed, false)::boolean                        as validation_passed
    from counts as c
    join area_names as n on n.area_level = c.area_level and n.area_id = c.area_id
    left join tagged as t on t.area_level = c.area_level and t.area_id = c.area_id and t.topic_id = c.topic_id
    left join label_json as lj
        on lj.area_level = c.area_level and lj.area_id = c.area_id
       and lj.proposition_slug = c.proposition_slug and lj.axis = c.axis
    -- The #1792 harness result for this proposition and axis on its current wording (#1985), as proposition_place_summary.
    left join (select distinct proposition_slug, question_version from {{ ref('proposition_meeting_reading') }}) as rv
        on rv.proposition_slug = c.proposition_slug
    -- Validation for the wording the readings were made under (#2111), not whichever wording was checked last.
    left join {{ ref('stg_jev__proposition_validation') }} as v
        on v.proposition_slug = c.proposition_slug and v.axis = c.axis and v.question_version = rv.question_version
)

select
    f.proposition_area_summary_id, f.area_level, f.area_id, f.area_name, f.state_code, f.state, f.topic_id,
    f.proposition_slug, f.axis, f.meetings_tagged, f.meetings_read, f.meetings_enough_evidence,
    f.for_only_meetings, f.against_only_meetings, f.both_heard_meetings, f.sides_heard_meetings,
    f.turn_balance_meetings, f.label_counts, f.meets_floor, f.validation_passed,
    (f.meets_floor and f.validation_passed)::boolean as publishable
from flagged as f
