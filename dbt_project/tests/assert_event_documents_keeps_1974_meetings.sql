{{ config(severity='error', tags=['event_documents', 'transcripts']) }}

/*
#1974: four real meeting transcripts that a Dec 2026 event_documents rebuild dropped must stay
in event_documents whenever they are still eligible (caption text, not junk-gated, not Canadian
CivicSearch).

Fails (returns rows) for any of those video_ids that has a qualifying bronze transcript and is
not excluded by the documented filters, yet has no event_documents row. Empty result = pass.
*/

with watched as (
    select * from (
        values
            ('FmMdDqbWyQs'),
            ('Fvksyr0c__s'),
            ('kIA2XXeU-cE'),
            ('yIaUCus30rQ')
    ) as v(video_id)
),

captioned as (
    select trim(t.video_id) as video_id
    from {{ source('bronze', 'bronze_event_youtube_transcript') }} t
    join watched w on w.video_id = trim(t.video_id)
    where length(trim(coalesce(t.raw_text, ''))) >= 100
      and lower(coalesce(trim(t.transcript_source), '')) not like 'excluded:%'
      and lower(coalesce(trim(t.transcript_source), '')) not like 'tombstone:%'
),

junk as (
    select b.video_id
    from {{ source('bronze', 'bronze_event_youtube') }} b
    where not exists (
        select 1 from {{ ref('event_youtube_with_jurisdiction') }} w
        where w.video_id = b.video_id
    )
),

non_us as (
    select c.vid_id as video_id
    from {{ ref('stg_civicsearch__event') }} c
    where c.location ~ '{{ canadian_location_regex() }}'
)

select c.video_id
from captioned c
where not exists (select 1 from {{ ref('event_documents') }} d where d.video_id = c.video_id)
  and not exists (select 1 from junk j where j.video_id = c.video_id)
  and not exists (select 1 from non_us n where n.video_id = c.video_id)
  and not exists (
      select 1 from {{ ref('int_youtube_gated_video') }} g where g.video_id = c.video_id
  )
