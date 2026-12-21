{{ config(severity='error') }}

/*
#3355: City of Northport, AL (northport_0155200) kept loading meetings on channel
UCJ-CNcKaCdmLsmUN1Hhk_6Q after 2026-05-18. Discovery did not stop; captions exist for
post-May uploads that YouTube still captions.

Output: one row when the warehouse regresses (no captioned post-May Northport video).
*/

with northport_after_may as (
    select b.video_id
    from {{ ref('meeting_video_jurisdiction') }} as m
    inner join {{ source('bronze', 'bronze_event_youtube') }} as b
        on b.video_id = m.video_id
    where m.jurisdiction_id = 'northport_0155200'
      and b.channel_id = 'UCJ-CNcKaCdmLsmUN1Hhk_6Q'
      and b.event_date > date '2026-05-18'
      and exists (
          select 1
          from {{ ref('event_documents') }} as d
          where d.video_id = b.video_id
            and d.document_type = 'transcript'
      )
)

select 'northport_missing_captioned_meetings_after_2026_05_18' as check_name
where not exists (select 1 from northport_after_may)
