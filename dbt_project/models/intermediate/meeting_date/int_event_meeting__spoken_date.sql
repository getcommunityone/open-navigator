{{
  config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key='video_id',
    on_schema_change='append_new_columns',
    post_hook=["{{ drop_spoken_dates_of_replaced_transcripts() }}"]
  )
}}

/*
    The date each of our own meeting transcripts states at its opening (#2271), for meeting_date_review.

    GRAIN: one row per video_id whose transcript (bronze_event_youtube_transcript, latest row per video) states a
    date in a meeting context (macros/spoken_meeting_date.sql).

    INCREMENTAL (#2276): reading every transcript's opening took about 8 minutes a build. A normal build reads only
    the transcripts landed or replaced since a day before the newest one already read (`transcript_last_updated`),
    and replaces those videos' rows. The mark moves only with transcripts that state a date, so a run of new
    transcripts with none is read again until one does; that stays far below a full read. The newest row of a video is always newer than the mark when it changed, so filtering before
    `distinct on` still picks the video's latest transcript. A replaced transcript that no longer states a date leaves
    no new row; the post_hook drops its old one. `dbt run --full-refresh -s int_event_meeting__spoken_date` rebuilds
    everything; it also drops rows whose transcript was deleted from bronze, which an incremental build keeps.
*/

{#- The table built before #2276 has no transcript_last_updated: read every transcript once, and dbt adds the
    column (on_schema_change). -#}
{%- set has_mark = false -%}
{%- if execute and is_incremental() -%}
    {%- set has_mark = 'transcript_last_updated' in (adapter.get_columns_in_relation(this) | map(attribute='name') | list) -%}
{%- endif %}

with

t as (
    select distinct on (video_id)
        video_id::text            as video_id,
        {{ strip_inline_timestamps('raw_text') }} as raw_text,  -- no "[0:04:18]" caption stamps (#4305)
        last_updated::timestamp   as transcript_last_updated
    from {{ source('bronze', 'bronze_event_youtube_transcript') }}
    where raw_text is not null and video_id is not null
    {% if is_incremental() and has_mark %}
      -- A day back from the mark: last_updated is the loader's transaction start, so a row committed during the
      -- last build can carry an earlier time. delete+insert keeps one row per video when a row is read again.
      and last_updated >= (
          select coalesce(max(transcript_last_updated), '1900-01-01'::timestamp) - interval '1 day' from {{ this }}
      )
    {% endif %}
    order by video_id, last_updated desc nulls last, id desc
),

matched as (
    select t.video_id, t.raw_text, t.transcript_last_updated, {{ spoken_date_match('t.raw_text') }} as r
    from t
)

select
    video_id,
    {{ spoken_date_from_match('r') }}                  as spoken_meeting_date,
    {{ spoken_weekday_for_match('raw_text', 'r') }}    as spoken_weekday,
    transcript_last_updated
from matched
where r is not null
