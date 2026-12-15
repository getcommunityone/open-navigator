{#-
  Planner statistics for every table dbt builds (#3697).

  Autovacuum analyzes a table only after more than 50 changed rows, and only up to a minute after commit. So a table
  under 50 rows never gets statistics, and a table built a moment ago has none when the next model in the run reads
  it. The planner then guesses. One unanalyzed 46-row table (student_event_video) turned a 4-minute topic_place_meeting
  build into a query that was still running after 9 hours.

  ensure_table_statistics: the project-wide post-hook for models and seeds (dbt_project.yml). It runs after commit, so
  the swapped-in table isn't locked while it works, and before any downstream model starts.
    * It does nothing when the table already has statistics, so an incremental run costs one catalog lookup.
    * It lists the columns on purpose: ANALYZE with a column list skips expression indexes (a to_tsvector index costs
      minutes) and leaves n_mod_since_analyze alone, so autovacuum still does its own full ANALYZE later.
    * tsvector columns are left to autovacuum: nothing joins on them and reading them back is slow.
    * event_documents has its own rule (event_documents_analyze).

  analyze_missing_statistics: the same for tables that are already built.
      dbt run-operation analyze_missing_statistics
-#}

{% macro _analyze_statement(relation_sql) -%}
    select string_agg(quote_ident(a.attname), ', ' order by a.attnum)
      into v_cols
    from pg_attribute a
    where a.attrelid = {{ relation_sql }} and a.attnum > 0 and not a.attisdropped
      and a.atttypid <> 'tsvector'::regtype;
    if v_cols is not null then
        execute format('analyze %s (%s)', {{ relation_sql }}::regclass, v_cols);
    end if;
{%- endmacro %}


{% macro ensure_table_statistics() -%}
{%- if model.config.materialized not in ('view', 'ephemeral', 'materialized_view') and this.identifier != 'event_documents' -%}
do $ensure_table_statistics$
declare
    v_oid  oid := to_regclass('{{ this }}');
    v_cols text;
begin
    if v_oid is null then
        return;
    end if;
    -- reltuples = -1: never analyzed, or truncated since (a dbt seed). An index build sets reltuples without collecting
    -- column statistics, so look for those too. A partitioned parent keeps its statistics under stainherit.
    if exists (select 1 from pg_class c where c.oid = v_oid and c.reltuples = -1)
       or not exists (select 1 from pg_statistic s where s.starelid = v_oid)
    then
        {{ _analyze_statement('v_oid') }}
    end if;
end
$ensure_table_statistics$
{%- endif -%}
{%- endmacro %}


{% macro analyze_missing_statistics(schemas=['gold', 'intermediate', 'staging', 'seeds', 'bronze']) %}
{%- if execute -%}
    {%- set found = run_query(
        "select c.oid::bigint, c.oid::regclass::text from pg_class c join pg_namespace n on n.oid = c.relnamespace "
        ~ "where c.relkind = 'r' and pg_relation_size(c.oid) > 0 and (c.reltuples = -1 or (c.reltuples > 0 and not exists "
        ~ "(select 1 from pg_statistic s where s.starelid = c.oid))) and n.nspname in ('"
        ~ schemas | join("', '") ~ "') and c.relname <> 'event_documents' order by 2"
    ) -%}
    {%- for row in found.rows -%}
        {%- do run_query(
            "do $analyze_missing$ declare v_oid oid := " ~ row[0] ~ "; v_cols text; begin "
            ~ _analyze_statement('v_oid') ~ " end $analyze_missing$"
        ) -%}
        {#- Commit each table: an ANALYZE that is cut off keeps the new reltuples but loses the column statistics. -#}
        {%- do run_query('commit') -%}
        {%- do log('analyzed ' ~ row[1], info=True) -%}
    {%- endfor -%}
    {%- do log('analyze_missing_statistics: ' ~ (found.rows | length) ~ ' tables had no statistics', info=True) -%}
{%- endif -%}
{% endmacro %}
