{% macro events_text_search_sync() -%}
{#-
    Post-hook for the incremental events_text_search (#2512). Keeps it equal to a full rebuild without reading
    transcript text again:

      1. Removals: rows whose bronze transcript is gone, now marked excluded:/tombstone:, or whose channel is now
         gated as junk (#1771) are removed.
      2. Changed transcripts: a bronze row updated after this table's copy but not re-inserted by this run (it now
         fails a filter, e.g. its text was emptied) is removed.
      3. event_id follows int_event_video_keys (the event mart is renumbered on every build), else the youtube
         catalog's event_id (the same fallback stg_bronze_event_youtube_transcript uses).

    Staging trims video_id, so bronze is matched on trim(video_id). On a first (non-incremental) build every step
    is a no-op.
-#}
delete from {{ this }} t
where not exists (
        select 1 from {{ source('bronze', 'bronze_event_youtube_transcript') }} b
        where trim(b.video_id) = t.video_id
          and lower(coalesce(trim(b.transcript_source), '')) not like 'excluded:%'
          and lower(coalesce(trim(b.transcript_source), '')) not like 'tombstone:%'
      );

{#- #2552: a separate statement, not OR'd into the one above: an OR'd NOT EXISTS can't be planned as a hash
    anti-join, so it ran row by row against bronze (23+ minutes before it was cancelled). -#}
delete from {{ this }} t
where t.video_id in (select video_id from {{ ref('int_youtube_gated_video') }});

delete from {{ this }} t
using {{ source('bronze', 'bronze_event_youtube_transcript') }} b
where trim(b.video_id) = t.video_id
  and coalesce(b.last_updated, b.created_at) > t.source_updated_at;

update {{ this }} t
set event_id = coalesce(k.event_id, y.event_id)
from {{ this }} t2
left join {{ ref('int_event_video_keys') }} k on k.video_id = t2.video_id
left join {{ source('bronze', 'bronze_event_youtube') }} y on y.video_id = t2.video_id
where t2.video_id = t.video_id
  and t.event_id is distinct from coalesce(k.event_id, y.event_id)
{%- endmacro %}
