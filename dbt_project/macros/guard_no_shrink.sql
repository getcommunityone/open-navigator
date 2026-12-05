{#
  guard_no_shrink (#1956): a post-hook for marts whose rows come from a billed, unrecoverable source (the Jev readings).

  dbt's table materialization builds the new table, renames the old one to `<name>__dbt_backup`, renames the new one in,
  then runs post-hooks inside the same transaction before it commits. This hook compares the two row counts there: when the
  new table has fewer than `min_ratio` of the old table's rows (and the old table had at least `min_old_rows`), it raises,
  the transaction rolls back, and the old table stays as it was. On 2026-12-05 a run over a thin bronze table took
  data_center_meeting_lean from 1,813 rows to 14 with no error; this stops that.

  A deliberate shrink: dbt run ... --vars '{allow_shrink: true}'.
#}
{% macro guard_no_shrink(min_ratio=0.8, min_old_rows=50) %}
  {%- if var('allow_shrink', false) -%}
    select 1
  {%- else -%}
    do $guard$
    declare old_n bigint; new_n bigint;
    begin
      if to_regclass('{{ this.schema }}."{{ this.identifier }}__dbt_backup"') is null then return; end if;
      execute 'select count(*) from {{ this.schema }}."{{ this.identifier }}__dbt_backup"' into old_n;
      select count(*) into new_n from {{ this }};
      if old_n >= {{ min_old_rows }} and new_n < old_n * {{ min_ratio }} then
        raise exception 'guard_no_shrink: {{ this }} would go from % rows to % (under {{ min_ratio }} of the table it replaces), so the old table is kept. If the shrink is intended, re-run with --vars ''{allow_shrink: true}''.', old_n, new_n;
      end if;
    end
    $guard$
  {%- endif -%}
{% endmacro %}
