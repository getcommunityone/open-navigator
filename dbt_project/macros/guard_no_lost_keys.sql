{#
  guard_no_lost_keys (#4523): keeps a nightly rebuild from dropping a row that was already there.

  The meeting list (meeting_browse) and the transcript tables under it are protected since the 2026-11-30 bronze drop
  (#1825): some of their sources lost rows, so a rebuild could quietly take meetings off the site. The nightly
  `nightly_meetings` selector rebuilds them anyway, and these hooks make that safe. Every key the table held before the
  run must still be there after it, unless it left for a reason the model records (the `excused` query); if one is
  missing, the hook raises inside the model's transaction, the transaction rolls back, and the table stays as it was.

  Two shapes, both in-transaction (never give these models a before-begin hook; see swap_guard.sql):

    * A `table` model (meeting_browse): add only the post-hook. dbt has renamed the old table to `<name>__dbt_backup` by
      the time post-hooks run, so the old keys are read from there.
    * An `incremental` model (event_documents, events_text_search): add guard_keys_snapshot(key) as an in-transaction
      pre-hook (after swap_guard() where the model has it) and guard_no_lost_keys(key, snapshot=true) as an
      in-transaction post-hook after the model's own sync hook. The snapshot is a temp table dropped at commit; with
      snapshot=true a missing snapshot raises, because it means the transaction ended early and the check would see
      nothing.

  excused: a query returning the values of `excuse_col` (default: the key) whose removal is expected, for example a
  channel gated as junk. Excused losses pass and are counted in a notice.

  A deliberate removal: dbt build ... --vars '{allow_lost_rows: true}' for every guarded model, or
  --vars '{allow_lost_rows: [event_documents]}' for the models named.
#}

{% macro _guard_keys_temp(this_rel) -%}
  "_guard_keys_{{ this_rel.identifier }}"
{%- endmacro %}

{% macro _guard_lost_rows_allowed(this_rel) -%}
  {%- set allowed = var('allow_lost_rows', false) -%}
  {{- 'yes' if (allowed is sameas true or (allowed is iterable and allowed is not string and this_rel.identifier in allowed)) else '' -}}
{%- endmacro %}

{% macro guard_keys_snapshot(key) %}
  {%- if _guard_lost_rows_allowed(this) -%}
    select 1
  {%- else -%}
    do $guard$
    begin
      if to_regclass('{{ this.schema }}."{{ this.identifier }}"') is null then
        create temp table {{ _guard_keys_temp(this) }} (k text) on commit drop;
        return;
      end if;
      execute 'create temp table {{ _guard_keys_temp(this) }} on commit drop as select distinct {{ key }}::text as k from {{ this }} where {{ key }} is not null';
    end
    $guard$
  {%- endif -%}
{% endmacro %}

{% macro guard_no_lost_keys(key, excused=none, excuse_col=none, snapshot=false, max_lost=0) %}
  {%- if _guard_lost_rows_allowed(this) -%}
    select 1
  {%- else -%}
    {%- if snapshot and excuse_col is not none and excuse_col != key -%}
      {{ exceptions.raise_compiler_error('guard_no_lost_keys: excuse_col must be the key when snapshot=true') }}
    {%- endif -%}
    {%- set ecol = excuse_col if excuse_col is not none else key -%}
    do $guard$
    declare old_src text; lost bigint; excused_n bigint; sample text;
    begin
      if to_regclass('pg_temp.{{ _guard_keys_temp(this) }}') is not null then
        old_src := 'select k, k as e from pg_temp.{{ _guard_keys_temp(this) }}';
      {%- if snapshot %}
      else
        raise exception 'guard_no_lost_keys: {{ this }} has no key snapshot from its pre-hook, so its transaction ended early (a before-begin hook?) and the check cannot run. Fix the hooks; see guard_no_lost_keys.sql.';
      {%- else %}
      elsif to_regclass('{{ this.schema }}."{{ this.identifier }}__dbt_backup"') is not null then
        old_src := 'select distinct {{ key }}::text as k, {{ ecol }}::text as e from {{ this.schema }}."{{ this.identifier }}__dbt_backup" where {{ key }} is not null';
      else
        return;
      {%- endif %}
      end if;
      execute 'create temp table "_guard_lost_{{ this.identifier }}" on commit drop as select o.k, o.e from (' || old_src || ') o '
        || 'where not exists (select 1 from {{ this }} n where n.{{ key }}::text = o.k)';
      {%- if excused is not none %}
      delete from "_guard_lost_{{ this.identifier }}" l
      where l.e in (select ex.x::text from ({{ excused }}) ex(x));
      get diagnostics excused_n = row_count;
      if excused_n > 0 then
        raise notice 'guard_no_lost_keys: {{ this }} let % {{ key }} value(s) go for a recorded reason', excused_n;
      end if;
      {%- endif %}
      select count(*), string_agg(k, ', ' order by k) filter (where rn <= 5) into lost, sample
      from (select k, row_number() over (order by k) as rn from "_guard_lost_{{ this.identifier }}") s;
      drop table "_guard_lost_{{ this.identifier }}";
      if lost > {{ max_lost }} then
        raise exception 'guard_no_lost_keys: {{ this }} would lose % {{ key }} value(s) it already had (for example %), so the run is rolled back and the table is kept. If the removal is intended, re-run with --vars ''{allow_lost_rows: [{{ this.identifier }}]}''.', lost, sample;
      end if;
    end
    $guard$
  {%- endif -%}
{% endmacro %}

{#
  guard_excused_transcripts (#4523): video_ids whose transcript may leave events_text_search and event_documents on
  purpose. Its bronze transcript row still exists (it was marked excluded:/tombstone:, its text changed, or its place
  moved out of scope), its channel is gated as junk (#1771), or it is an Open Publica row whose YouTube recording now
  has a transcript in bronze_event_youtube_transcript (#5404, so int_event_documents__source keeps the YouTube row
  instead of counting the meeting twice). An archive.org row ('ia:', #5700) may leave while its caption file is still held:
  its YouTube recording got a transcript, or a new upload showed that its channel films several towns. Uses bronze sources only so events_text_search does not form a ref() cycle.
  A transcript whose bronze row is GONE (without a matching YouTube transcript for an Open Publica row) is not excused:
  that is the loss the 2026-11-30 drop caused, and the guard stops it.
#}
{% macro guard_excused_transcripts() -%}
select trim(b.video_id) from {{ source('bronze', 'bronze_event_youtube_transcript') }} b
union
select g.video_id from {{ ref('int_youtube_gated_video') }} g
union
select 'openpublica:' || trim(m.meeting_id)
from {{ source('bronze', 'bronze_openpublica_meeting') }} m
where nullif(trim(m.video_id), '') is not null
  and not exists (
    select 1 from {{ ref('int_youtube_gated_video') }} g
    where g.video_id = trim(m.video_id)
  )
  and exists (
    select 1 from {{ source('bronze', 'bronze_event_youtube_transcript') }} b
    where trim(b.video_id) = trim(m.video_id)
      and lower(coalesce(trim(b.transcript_source), '')) not like 'excluded:%'
      and lower(coalesce(trim(b.transcript_source), '')) not like 'tombstone:%'
      -- octet_length reads the TOAST header without decompressing raw_text (#5404).
      and coalesce(octet_length(b.raw_text), 0) >= 100
  )
union
select 'ia:' || trim(a.identifier) from {{ source('bronze', 'bronze_internet_archive_transcript') }} a
{%- endmacro %}

{#
  guard_excused_meetings (#4523): for meeting_browse. A meeting may leave the list only when its transcript left
  event_documents, whose own guard lets a transcript go only for a recorded reason (guard_excused_transcripts). Any
  other meeting that disappears stops the run.
#}
{% macro guard_excused_meetings() -%}
select b.video_id from {{ this.schema }}."{{ this.identifier }}__dbt_backup" b
where b.video_id is not null
  and not exists (select 1 from {{ ref('event_documents') }} d where d.video_id = b.video_id)
{%- endmacro %}
