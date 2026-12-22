{{ config(severity='error') }}

/*
#4669: LocalView and YouTube captions file Hammond, IN meetings under state_code = 'IL',
jurisdiction_name = 'Hammond'. source_place_correction redirects them to hammond_1831000
(IN) in int_recorded_meeting, and youtube_channel_attribution_override redirects channel
UCjR3TFszkP48sdFUK3IW0kA in event_youtube_with_jurisdiction.

Output: one row per failed check.
*/

with doc_source as (
    select distinct on (d.video_id)
        d.video_id,
        nullif(trim(d.document_source), '')   as document_source,
        nullif(trim(d.state_code), '')        as state_code,
        nullif(trim(d.jurisdiction_name), '') as jurisdiction_name
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and nullif(trim(d.video_id), '') is not null
      and d.content_tsv is not null
      and d.event_date is not null
      and d.event_date <= current_date
    order by d.video_id, d.content_length desc nulls last
),

checks as (
    select 'hammond_il_left_in_recorded_meeting' as check_name
    where exists (
        select 1
        from {{ ref('int_recorded_meeting') }} as r
        inner join doc_source as d on d.video_id = r.video_id
        where d.document_source in ('localview', 'youtube_transcript_api')
          and d.state_code = 'IL'
          and d.jurisdiction_name = 'Hammond'
          and r.jurisdiction_id = 'hammond_1732499'
    )
    union all
    select 'hammond_in_missing_from_recorded_meeting' as check_name
    where not exists (
        select 1
        from {{ ref('int_recorded_meeting') }} as r
        inner join doc_source as d on d.video_id = r.video_id
        where d.document_source = 'localview'
          and d.state_code = 'IL'
          and d.jurisdiction_name = 'Hammond'
          and r.jurisdiction_id = 'hammond_1831000'
          and r.state_code = 'IN'
    )
    union all
    select 'hammond_il_left_in_place_transcribed_meeting' as check_name
    where exists (
        select 1
        from {{ ref('place_transcribed_meeting') }} as p
        inner join doc_source as d on d.video_id = p.video_id
        where d.document_source in ('localview', 'youtube_transcript_api')
          and d.state_code = 'IL'
          and d.jurisdiction_name = 'Hammond'
          and p.jurisdiction_id = 'hammond_1732499'
    )
    union all
    select 'hammond_in_missing_from_place_transcribed_meeting' as check_name
    where not exists (
        select 1
        from {{ ref('place_transcribed_meeting') }} as p
        where p.jurisdiction_id = 'hammond_1831000'
    )
)
select * from checks
