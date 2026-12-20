{{ config(severity='error') }}

/*
#4810: LocalView files City of Santa Clara (0669084) videos under state_code = 'CA',
jurisdiction_name = 'Santa Clarita' (0669088), and mixes Ypsilanti Township
(UCu73ZXEpzlx-clzs0Cg-6UQ, st_fips = 2689160) with City of Ypsilanti
(UCdt2va7KtXTckQ_eWPrC1-Q, st_fips = 2689140) under jurisdiction_name = 'Ypsilanti'.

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
    select 'santa_clarita_holds_localview_santa_clara' as check_name
    where exists (
        select 1
        from {{ ref('int_recorded_meeting') }} as r
        inner join doc_source as d on d.video_id = r.video_id
        where d.document_source = 'localview'
          and d.state_code = 'CA'
          and d.jurisdiction_name = 'Santa Clarita'
          and r.jurisdiction_id = 'santa_clarita_0669088'
    )
    union all
    select 'santa_clara_missing_localview_meetings' as check_name
    where not exists (
        select 1
        from {{ ref('int_recorded_meeting') }} as r
        inner join doc_source as d on d.video_id = r.video_id
        where d.document_source = 'localview'
          and d.state_code = 'CA'
          and d.jurisdiction_name = 'Santa Clarita'
          and r.jurisdiction_id = 'santa_clara_0669084'
          and r.state_code = 'CA'
    )
    union all
    select 'santa_clarita_left_in_place_transcribed_meeting' as check_name
    where exists (
        select 1
        from {{ ref('place_transcribed_meeting') }} as p
        inner join doc_source as d on d.video_id = p.video_id
        where d.document_source = 'localview'
          and d.state_code = 'CA'
          and d.jurisdiction_name = 'Santa Clarita'
          and p.jurisdiction_id = 'santa_clarita_0669088'
    )
    union all
    select 'ypsilanti_city_holds_township_channel' as check_name
    where exists (
        select 1
        from {{ ref('int_recorded_meeting') }} as r
        inner join intermediate.int_localview_youtube_video_channels as lv on lv.video_id = r.video_id
        where lv.channel_id = 'UCu73ZXEpzlx-clzs0Cg-6UQ'
          and r.jurisdiction_id = 'ypsilanti_2689140'
    )
    union all
    select 'ypsilanti_township_missing_from_recorded_meeting' as check_name
    where not exists (
        select 1
        from {{ ref('int_recorded_meeting') }} as r
        inner join intermediate.int_localview_youtube_video_channels as lv on lv.video_id = r.video_id
        where lv.channel_id = 'UCu73ZXEpzlx-clzs0Cg-6UQ'
          and r.jurisdiction_id = 'ypsilanti_charter_2616189160'
          and r.state_code = 'MI'
    )
    union all
    select 'ypsilanti_city_holds_township_in_place_transcribed_meeting' as check_name
    where exists (
        select 1
        from {{ ref('place_transcribed_meeting') }} as p
        inner join intermediate.int_localview_youtube_video_channels as lv on lv.video_id = p.video_id
        where lv.channel_id = 'UCu73ZXEpzlx-clzs0Cg-6UQ'
          and p.jurisdiction_id = 'ypsilanti_2689140'
    )
    union all
    select 'ypsilanti_city_lost_own_channel' as check_name
    where not exists (
        select 1
        from {{ ref('int_recorded_meeting') }} as r
        inner join intermediate.int_localview_youtube_video_channels as lv on lv.video_id = r.video_id
        where lv.channel_id = 'UCdt2va7KtXTckQ_eWPrC1-Q'
          and r.jurisdiction_id = 'ypsilanti_2689140'
    )
)
select * from checks
