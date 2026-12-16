{% macro meeting_passage_speaker_scan_table() -%}
{#- #3900: one row per recording, the input_hash it was last scanned with. Read by
    meeting_passage_speaker's changed_videos CTE and updated by meeting_passage_speaker_sync(). -#}
create table if not exists {{ this.schema }}.meeting_passage_speaker_scan (
    video_id text primary key,
    input_hash text not null,
    scanned_at timestamptz not null
)
{%- endmacro %}

{% macro meeting_passage_speaker_sync() -%}
{#-
    Post-hook for incremental meeting_passage_speaker (#3900, follow-up to #3469 / #3771).
    Keeps incremental builds strictly identical to a full rebuild:
      1. Removes stale rows from every recomputed recording whose fingerprint changed
         (including recordings that now produce 0 qualifying passages, or passages that
         no longer qualify due to a second intro or unlocated fragment).
      2. Removes rows for recordings that left int_meeting_passage_speaker_input
         (school-board recordings or recordings with no remaining introductions).
      3. On --vars '{full_run: true}', removes any row this run did not produce.
      4. Syncs meeting_passage_speaker_scan to the current int_meeting_passage_speaker_input.
-#}
{% if is_incremental() %}
delete from {{ this }} t
where t.attributed_at is distinct from '{{ run_started_at }}'::timestamp
  and (
      not exists (
          select 1
          from {{ ref('int_meeting_passage_speaker_input') }} inp
          where inp.video_id = t.video_id
      )
      or exists (
          select 1
          from {{ ref('int_meeting_passage_speaker_input') }} inp
          left join {{ this.schema }}.meeting_passage_speaker_scan sc
              on sc.video_id = inp.video_id
          where inp.video_id = t.video_id
            and (sc.video_id is null or sc.input_hash is distinct from inp.input_hash)
      )
      {% if var('full_run', false) %}
      or true
      {% endif %}
  );
{% endif %}

delete from {{ this.schema }}.meeting_passage_speaker_scan sc
where not exists (
    select 1
    from {{ ref('int_meeting_passage_speaker_input') }} inp
    where inp.video_id = sc.video_id
);

insert into {{ this.schema }}.meeting_passage_speaker_scan (video_id, input_hash, scanned_at)
select inp.video_id, inp.input_hash, '{{ run_started_at }}'::timestamptz
from {{ ref('int_meeting_passage_speaker_input') }} inp
on conflict (video_id) do update
set input_hash = excluded.input_hash,
    scanned_at = excluded.scanned_at
where {{ this.schema }}.meeting_passage_speaker_scan.input_hash is distinct from excluded.input_hash
{%- endmacro %}
