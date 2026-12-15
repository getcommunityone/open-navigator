{{ config(tags=['data_quality', 'youtube', 'event_documents']) }}

-- #3381: a served transcript of a hand-reviewed video (seed youtube_channel_attribution_override) carries the reviewed
-- place, whatever its event says. A row here is a transcript still on the place the review moved the video away from
-- (before the fix: 6,024, every one tied to a LocalView event). Fix: rebuild event_documents, or run
-- repair_youtube_channel_attribution, which patches it in place.

select
    d.video_id,
    o.jurisdiction_id    as reviewed_jurisdiction_id,
    o.jurisdiction_name  as reviewed_jurisdiction_name,
    d.jurisdiction_name  as served_jurisdiction_name,
    o.state_code         as reviewed_state_code,
    d.state_code         as served_state_code
from {{ ref('event_documents') }} d
join {{ ref('int_youtube__attribution_override') }} o on o.video_id = d.video_id
where d.jurisdiction_name is distinct from o.jurisdiction_name
   or d.state_code is distinct from o.state_code
