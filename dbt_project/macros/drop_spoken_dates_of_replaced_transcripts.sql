{#
  post_hook of int_event_meeting__spoken_date (#2276). An incremental build replaces the rows of videos whose
  transcript changed, but a new transcript that no longer states a date gives no row to replace the old one with.
  Drop every row whose transcript is older than the video's latest transcript in bronze: a row the build just wrote
  carries that latest time, so only such leftovers go. No-op on a full refresh (every row is current).
  It reads only video_id and last_updated, not the transcript text, so it is cheap next to the opening scan.
#}
{% macro drop_spoken_dates_of_replaced_transcripts() %}
  {% if is_incremental() %}
    {#- transcript_last_updated is there by now: on_schema_change adds it before the hook runs. -#}
    delete from {{ this }} s
    using (
        select video_id::text as video_id, max(last_updated)::timestamp as latest
        from {{ source('bronze', 'bronze_event_youtube_transcript') }}
        where raw_text is not null and video_id is not null
        group by 1
    ) b
    where b.video_id = s.video_id
      and (
          b.latest > s.transcript_last_updated
          -- rows from the table built before #2276 have no mark; one the upgrade run didn't rewrite no longer
          -- states a date
          or (s.transcript_last_updated is null and b.latest is not null)
      )
  {% else %}
    select 1
  {% endif %}
{% endmacro %}
