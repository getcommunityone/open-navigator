{#
  guard_no_lost_keys (#4523): keeps a nightly rebuild from dropping a row that was already there.

  The meeting list (meeting_browse) and the transcript tables under it are protected since the 2026-11-30 bronze drop
  (#1825): some of their sources lost rows, so a rebuild could quietly take meetings off the site. The nightly
  `nightly_meetings` selector rebuilds them anyway, and these hooks make that safe. Every key the table held before the
  run must still be there after it; if one is missing, the hook raises inside the model's transaction, the transaction
  rolls back, and the table stays exactly as it was.

  Two shapes, both in-transaction (never give these models a before-begin hook; see swap_guard.sql):

    * A `table` model (meeting_browse): add only the post-hook. dbt has renamed the old table to `<name>__dbt_backup` by
      the time post-hooks run, so the old keys are read from there.
    * An `incremental` model (event_documents, events_text_search): add guard_keys_snapshot(key) as an in-transaction
      pre-hook (after swap_guard() where the model has it) and guard_no_lost_keys(key) as an in-transaction post-hook
      after the model's own sync hook. The snapshot is a temp table dropped at commit.

  A deliberate removal (a takedown, a junk-channel purge): dbt build ... --vars '{allow_lost_rows: true}'.
#}

{% macro _guard_keys_temp(this_rel) -%}
  "_guard_keys_{{ this_rel.identifier }}"
{%- endmacro %}

{% macro guard_keys_snapshot(key) %}
  {%- if var('allow_lost_rows', false) -%}
    select 1
  {%- else -%}
    do $guard$
    begin
      if to_regclass('{{ this.schema }}."{{ this.identifier }}"') is null then return; end if;
      execute 'create temp table {{ _guard_keys_temp(this) }} on commit drop as select distinct {{ key }} as k from {{ this }} where {{ key }} is not null';
    end
    $guard$
  {%- endif -%}
{% endmacro %}

{% macro guard_no_lost_keys(key, max_lost=0) %}
  {%- if var('allow_lost_rows', false) -%}
    select 1
  {%- else -%}
    do $guard$
    declare old_src text; lost bigint; sample text;
    begin
      if to_regclass('pg_temp.{{ _guard_keys_temp(this) }}') is not null then
        old_src := 'select k from pg_temp.{{ _guard_keys_temp(this) }}';
      elsif to_regclass('{{ this.schema }}."{{ this.identifier }}__dbt_backup"') is not null then
        old_src := 'select distinct {{ key }} as k from {{ this.schema }}."{{ this.identifier }}__dbt_backup" where {{ key }} is not null';
      else
        return;
      end if;
      execute 'select count(*), string_agg(k::text, '', '') filter (where rn <= 5) from ('
        || 'select o.k, row_number() over (order by o.k::text) as rn from (' || old_src || ') o '
        || 'where not exists (select 1 from {{ this }} n where n.{{ key }} = o.k)) lost_keys'
        into lost, sample;
      if lost > {{ max_lost }} then
        raise exception 'guard_no_lost_keys: {{ this }} would lose % {{ key }} value(s) it already had (for example %), so the run is rolled back and the table is kept. If the removal is intended, re-run with --vars ''{allow_lost_rows: true}''.', lost, sample;
      end if;
    end
    $guard$
  {%- endif -%}
{% endmacro %}
