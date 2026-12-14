{{
    config(
        materialized='table',
        tags=['marts', 'civic', 'interestingness', 'review'],
        contract={'enforced': true}
    )
}}

/*
gold.decision_place_review — meetings whose decisions need a person to name their
government (#3472).

GRAIN: one row per event_meeting_id that has decisions and either no resolved
government or a source conflict (int_civic__decision_place.review_reason):

  state_conflict          a meeting label names another state than the meeting is filed
                          under (e.g. "City of Dover, New Hampshire" on an MA meeting);
  meeting_video_disagree  the meeting's jurisdiction id and its video's government differ
                          and are not a county and a place in it (the video's is kept);
  ambiguous_name          no source resolved and a label matched several governments;
  unmatched               no source resolved and no label matched (never the county).

Not served: a working list for whoever fixes meeting records. A meeting is listed once,
with the first reason that applies to any of its decisions.

PK : event_meeting_id
FK : event_meeting_id -> event_meeting
*/

with flagged as (
    select
        meeting_id,
        video_id,
        meeting_jurisdiction,
        video_jurisdiction_id,
        meeting_state_code,
        review_reason,
        jurisdiction_id,
        case review_reason
            when 'state_conflict'         then 1
            when 'meeting_video_disagree' then 2
            when 'ambiguous_name'         then 3
            when 'unmatched'              then 4
        end as reason_rank
    from {{ ref('int_civic__decision_place') }}
    where review_reason is not null
),

per_meeting as (
    select
        meeting_id,
        min(reason_rank)                                   as reason_rank,
        count(*)                                           as decision_count,
        count(*) filter (where jurisdiction_id is null)    as unresolved_decision_count,
        min(jurisdiction_id)                               as resolved_jurisdiction_id
    from flagged
    group by 1
)

select distinct on (f.meeting_id)
    f.meeting_id::integer                 as event_meeting_id,
    f.video_id::text                      as video_id,
    f.meeting_jurisdiction::text          as meeting_jurisdiction,
    f.video_jurisdiction_id::text         as video_jurisdiction_id,
    f.meeting_state_code::text            as state_code,
    f.review_reason::text                 as reason,
    p.resolved_jurisdiction_id::text      as resolved_jurisdiction_id,
    p.decision_count::integer             as decision_count,
    p.unresolved_decision_count::integer  as unresolved_decision_count
from flagged as f
join per_meeting as p
  on p.meeting_id = f.meeting_id
 and p.reason_rank = f.reason_rank
order by f.meeting_id
