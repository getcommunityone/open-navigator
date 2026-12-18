{{ config(materialized='table', tags=['marts', 'data_centers', 'serving', 'sentiment']) }}

/*
    Who spoke for and against, and how the vote went, per meeting where a data center came
    up (#930). Grain: one row per event_meeting (the preferred analysis of one recording).

    A meeting has a row when any of these holds:
      * its recording has a passage in data_center_meeting_mention (the meeting's own words
        say a data center word);
      * it has a data center action under the same rule as the Decisions list (#945);
      * it has a public comment that int_data_center__public_comment counts.
    Only analysed meetings can have a row, so this is a subset of the recordings in
    data_center_meeting_mention. The meeting id is event_meeting's stable id.

    SPEAKERS: public speakers on a data center item only (the rule and its known misses are
    in int_data_center__public_comment), each speaker once per meeting, by the side on
    data centers (data_center_side_on_centers, #3748), not the side on the agenda item.
    A speaker whose side is unknown (null) is in none of the four counts. 0 means the
    meeting was analysed and no such speaker was found.

    VOTES: event_decision.vote_tally is JSONB {"yes": n, "no": n}; either value may be a
    number, a numeric string or null. A decision has a recorded tally only when BOTH parse
    as whole numbers. dc_decisions reads only the recording's preferred analysis
    (int_preferred_event_analysis mapped through int_event_meeting_key, the same rule as
    data_center_decision, #1299, #2695) so superseded analyses in append-only event_decision
    never drift the vote tiles from the drill-down list. event_decision.analysis_id is the
    stable meeting id, not the bronze analysis id. decisions_with_tally counts those among the meeting's data center
    decisions; votes_for / votes_against sum them and are NULL (not 0) when there is none.
    Votes on uncontested (consent) items are not in event_decision and are not counted.
    Design: web_docs/docs/development/data-center-who-spoke-up.md

    #2904: Open Publica meetings (source 'openpublica', event_meeting_id null, video_id 'openpublica:' || meeting_id)
    join the same rows: speakers are the named people in sided or concerned public comments on a data center
    (officials excluded; "First L."), votes are the data center votes of int_data_center_openpublica__vote. A meeting
    that is also a YouTube recording we read stays a YouTube row.
*/

{%- set dc_regex = data_center_regex() %}
{%- set whole_number = "'^[0-9]+(\\.0+)?$'" %}

with preferred as (
    -- The preferred bronze analysis's meeting, through the video (#2695).
    select distinct k.event_meeting_id
    from {{ ref('int_preferred_event_analysis') }} as p
    inner join {{ ref('int_event_meeting_key') }} as k
        on k.analysis_source_id = p.analysis_id
),

meetings as (
    select event_meeting_id, video_id, meeting_date, event_date, jurisdiction_name, state_code, state
    from (
        select
            *,
            row_number() over (partition by event_meeting_id order by extracted_at desc) as _rn
        from {{ ref('event_meeting') }}
    ) as m
    where _rn = 1
      -- #3009: a recap, highlight reel, news conference or ceremony is not a meeting of a public body.
      and video_id not in (select video_id from {{ ref('int_not_a_meeting_recording') }})
      -- #1992: event_meeting is append-only, so a superseded analysis of a recording can still sit
      -- there. The grain is the preferred analysis of one recording, the same rule as dc_decisions.
      and event_meeting_id in (select event_meeting_id from preferred)
),

mention_videos as (
    select video_id, max(meeting_date) as meeting_date
    from {{ ref('data_center_meeting_mention') }}
    group by video_id
),

dc_decisions as (
    select
        d.analysis_id as event_meeting_id,
        d.event_decision_id,
        case when (d.vote_tally ->> 'yes') ~ {{ whole_number }} and (d.vote_tally ->> 'no') ~ {{ whole_number }}
             then (d.vote_tally ->> 'yes')::numeric::integer end as votes_yes,
        case when (d.vote_tally ->> 'yes') ~ {{ whole_number }} and (d.vote_tally ->> 'no') ~ {{ whole_number }}
             then (d.vote_tally ->> 'no')::numeric::integer end  as votes_no
    from (
        select distinct on (event_decision_id)
            event_decision_id, analysis_id, headline, outcome, vote_tally
        from {{ ref('event_decision') }}
        order by event_decision_id, extracted_at desc
    ) as d
    inner join preferred as pa on pa.event_meeting_id = d.analysis_id
    where {{ is_data_center_decision('d.headline', 'd.outcome') }}
),

votes as (
    select
        event_meeting_id,
        count(*) filter (where votes_yes is not null)::integer as decisions_with_tally,
        sum(votes_yes)::integer                                as votes_for,
        sum(votes_no)::integer                                 as votes_against
    from dc_decisions
    group by event_meeting_id
),

speakers as (
    select
        event_meeting_id,
        count(*) filter (where side_on_data_centers = 'for')::integer      as speakers_for,
        count(*) filter (where side_on_data_centers = 'against')::integer  as speakers_against,
        count(*) filter (where side_on_data_centers = 'question')::integer as speakers_question,
        count(*) filter (where side_on_data_centers = 'neutral')::integer  as speakers_neutral
    from (
        select
            event_meeting_id,
            {{ data_center_side_on_centers('stance_bucket', 'decision_headline', 'stance_evidence') }} as side_on_data_centers
        from {{ ref('int_data_center__public_comment') }}
        where is_counted
    ) as sided
    group by event_meeting_id
),

commented as (
    select distinct event_meeting_id from {{ ref('int_data_center__public_comment') }}
),

dated as (
    select
        m.*,
        coalesce(
            mv.meeting_date,
            case when m.meeting_date ~ '^\d{4}-\d{2}-\d{2}$' then m.meeting_date::date end,
            case when m.event_date ~ '^\d{4}-\d{2}-\d{2}$' then m.event_date::date end
        ) as meeting_day,
        (mv.video_id is not null) as has_mention
    from meetings as m
    left join mention_videos as mv on mv.video_id = m.video_id
),

-- #2904: Open Publica meetings (not already read as a YouTube recording). Speakers: the named people in sided or
-- concerned public comments that say a data center word (officials excluded, each speaker once per meeting).
-- Votes: the data center votes in int_data_center_openpublica__vote (a tally only when both counts are present).
op_votes as (
    select
        meeting_key,
        count(*) filter (where votes_for is not null)::integer as decisions_with_tally,
        sum(votes_for)::integer                                as votes_for,
        sum(votes_against)::integer                            as votes_against
    from {{ ref('int_data_center_openpublica__vote') }}
    group by meeting_key
),

op_speakers as (
    select
        'openpublica:' || meeting_id as meeting_key,
        count(distinct speaker_display) filter (where side = 'for')::integer           as speakers_for,
        count(distinct speaker_display) filter (where side = 'against')::integer       as speakers_against,
        -- #2991: "Asked a question" counts speakers who asked; one who only raised concerns took no side (neutral).
        count(distinct speaker_display) filter (where side = 'asked_question')::integer as speakers_question,
        count(distinct speaker_display) filter (where side = 'concerns_only')::integer  as speakers_neutral
    from (
        -- #4040: the side on data centers where the comment was read against the data-centers questions
        select c.meeting_id, c.speaker_display, {{ openpublica_side_on_centers('c.side', 'ds') }} as side
        from {{ ref('openpublica_meeting_comment') }} as c
        left join {{ ref('openpublica_meeting_vote') }} as v on v.openpublica_meeting_vote_id = c.openpublica_meeting_vote_id
        left join {{ ref('int_openpublica_comment__data_center_side') }} as ds
            on ds.openpublica_meeting_comment_id = c.openpublica_meeting_comment_id
        where c.speaker_display is not null
          and not coalesce(c.is_official, false)
          and (c.comment_text ~* '{{ dc_regex }}' or v.outcome_text ~* '{{ dc_regex }}')
    ) as q
    group by 1
),

op_meetings as (
    select
        mo.meeting_id,
        'openpublica:' || mo.meeting_id as meeting_key,
        case when mo.meeting_date > current_date then null else mo.meeting_date end as meeting_date,
        mo.jurisdiction_name, mo.state_code, mo.state_name
    from {{ ref('meeting_openpublica') }} as mo
    where mo.state_code is not null
      and (
          'openpublica:' || mo.meeting_id in (select video_id from mention_videos)
          or 'openpublica:' || mo.meeting_id in (select meeting_key from op_votes)
          or 'openpublica:' || mo.meeting_id in (select meeting_key from op_speakers)
      )
),

yt_rows as (
select
    md5('data_center_meeting_position|' || m.event_meeting_id::text)::text as data_center_meeting_position_id,
    m.event_meeting_id::integer                                 as event_meeting_id,
    m.video_id::text                                            as video_id,
    -- a date later than the load date is a wrong source date (#472): unknown is better than wrong
    (case when m.meeting_day > current_date then null else m.meeting_day end)::date as meeting_date,
    m.jurisdiction_name::text                                   as jurisdiction_name,
    m.state_code::text                                          as state_code,
    m.state::text                                               as state,
    coalesce(s.speakers_for, 0)::integer                        as speakers_for,
    coalesce(s.speakers_against, 0)::integer                    as speakers_against,
    coalesce(s.speakers_question, 0)::integer                   as speakers_question,
    coalesce(s.speakers_neutral, 0)::integer                    as speakers_neutral,
    coalesce(v.decisions_with_tally, 0)::integer                as decisions_with_tally,
    (case when coalesce(v.decisions_with_tally, 0) > 0 then v.votes_for end)::integer     as votes_for,
    (case when coalesce(v.decisions_with_tally, 0) > 0 then v.votes_against end)::integer as votes_against,
    'youtube'::text                                             as source,
    null::text                                                  as meeting_id
from dated as m
left join speakers as s on s.event_meeting_id = m.event_meeting_id
left join votes as v on v.event_meeting_id = m.event_meeting_id
left join commented as c on c.event_meeting_id = m.event_meeting_id
where m.has_mention
   or v.event_meeting_id is not null
   or c.event_meeting_id is not null
),

op_rows as (
    select
        md5('data_center_meeting_position|openpublica|' || m.meeting_id)::text as data_center_meeting_position_id,
        null::integer                                           as event_meeting_id,
        m.meeting_key::text                                     as video_id,
        m.meeting_date::date                                    as meeting_date,
        m.jurisdiction_name::text                               as jurisdiction_name,
        m.state_code::text                                      as state_code,
        m.state_name::text                                      as state,
        coalesce(s.speakers_for, 0)::integer                    as speakers_for,
        coalesce(s.speakers_against, 0)::integer                as speakers_against,
        coalesce(s.speakers_question, 0)::integer               as speakers_question,
        coalesce(s.speakers_neutral, 0)::integer                as speakers_neutral,
        coalesce(v.decisions_with_tally, 0)::integer            as decisions_with_tally,
        (case when coalesce(v.decisions_with_tally, 0) > 0 then v.votes_for end)::integer     as votes_for,
        (case when coalesce(v.decisions_with_tally, 0) > 0 then v.votes_against end)::integer as votes_against,
        'openpublica'::text                                     as source,
        m.meeting_id::text                                      as meeting_id
    from op_meetings as m
    left join op_speakers as s on s.meeting_key = m.meeting_key
    left join op_votes as v on v.meeting_key = m.meeting_key
)

select * from yt_rows
union all
select * from op_rows
