{{ config(severity='error') }}

/*
#4678: single-government small-town wrong-place fixes from the #4669 audit
(Miami TX -> North Miami FL, Alpha IL -> Phillipsburg NJ, Arkansas City AR -> Lowell AR,
Montezuma town CO -> Montezuma County CO), plus verifying int_recorded_meeting honors
int_youtube__attribution_override (including NULL unattributed overrides).

The right-place check doesn't ask for the source's wrong label: event_documents takes the reviewed place once it
syncs (#5067), so the label may already be corrected (#5070). The wrong-place check covers any label still wrong.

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

expected(document_source, state_code, jurisdiction_name, wrong_id, right_id, right_state) as (
    values
        ('localview', 'TX', 'Miami', 'miami_4847988', 'north_miami_1249450', 'FL'),
        ('youtube_transcript_api', 'TX', 'Miami', 'miami_4847988', 'north_miami_1249450', 'FL'),
        ('localview', 'IL', 'Alpha', 'alpha_1700971', 'phillipsburg_3458350', 'NJ'),
        ('localview', 'AR', 'Arkansas City', 'arkansas_city_0501990', 'lowell_0541720', 'AR'),
        ('youtube_transcript_api', 'AR', 'Arkansas City', 'arkansas_city_0501990', 'lowell_0541720', 'AR'),
        ('localview', 'CO', 'Montezuma', 'montezuma_0851690', 'montezuma_08083', 'CO'),
        ('youtube_transcript_api', 'CO', 'Montezuma', 'montezuma_0851690', 'montezuma_08083', 'CO')
),

checks as (
    select 'wrong_place_remaining:' || e.wrong_id || ':' || e.document_source as check_name
    from expected as e
    where exists (
        select 1
        from {{ ref('int_recorded_meeting') }} as r
        inner join doc_source as d on d.video_id = r.video_id
        where d.document_source = e.document_source
          and d.state_code = e.state_code
          and d.jurisdiction_name = e.jurisdiction_name
          and r.jurisdiction_id = e.wrong_id
    )
    union all
    select 'right_place_missing:' || e.right_id || ':' || e.document_source as check_name
    from expected as e
    where not exists (
        select 1
        from {{ ref('int_recorded_meeting') }} as r
        inner join doc_source as d on d.video_id = r.video_id
        where d.document_source = e.document_source
          and r.jurisdiction_id = e.right_id
          and r.state_code = e.right_state
    )
    union all
    select 'youtube_override_ignored:' || r.video_id as check_name
    from {{ ref('int_recorded_meeting') }} as r
    inner join {{ ref('int_youtube__attribution_override') }} as o on o.video_id = r.video_id
    where r.jurisdiction_id is distinct from o.jurisdiction_id
    union all
    select 'montezuma_town_left_in_place_transcribed_meeting:' || p.video_id as check_name
    from {{ ref('place_transcribed_meeting') }} as p
    inner join doc_source as d on d.video_id = p.video_id
    where d.document_source in ('localview', 'youtube_transcript_api')
      and d.state_code = 'CO'
      and d.jurisdiction_name = 'Montezuma'
      and p.jurisdiction_id = 'montezuma_0851690'
    union all
    -- Three regional channels (Somervell County TX, Sac County IA, Woods County OK) were filed under one tiny town each.
    -- Every reviewed row counts here, including videos only LocalView holds, which the override table above leaves out.
    select 'reviewed_row_ignored:' || r.video_id as check_name
    from {{ ref('int_recorded_meeting') }} as r
    inner join {{ ref('youtube_channel_attribution_override') }} as s on s.video_id = r.video_id
    where s.issue::text = '4678'
      and r.jurisdiction_id is distinct from nullif(trim(s.jurisdiction_id), '')
)
select * from checks
