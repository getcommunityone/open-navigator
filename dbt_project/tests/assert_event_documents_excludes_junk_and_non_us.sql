{{ config(severity='error', tags=['event_documents', 'transcripts']) }}

/*
#533: event_documents never serves a transcript from a junk-gated channel or a
Canadian CivicSearch meeting.

  - junk gate: video_id is in int_youtube_gated_video (same direct gate the mart
    uses; #1974 stopped proxying through absence from event_youtube_with_jurisdiction);
  - non-US: the CivicSearch location ends in a Canadian province or territory.

Output: one row per offending video_id with the reason.
*/

select d.video_id, 'junk_gated'::text as reason
from {{ ref('event_documents') }} d
where exists (
    select 1 from {{ ref('int_youtube_gated_video') }} g
    where g.video_id = d.video_id
)

union all

select d.video_id, 'non_us_civicsearch'::text as reason
from {{ ref('event_documents') }} d
join {{ ref('stg_civicsearch__event') }} c on c.vid_id = d.video_id
where c.location ~ '{{ canadian_location_regex() }}'
