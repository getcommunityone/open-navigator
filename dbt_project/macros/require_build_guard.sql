{#-
  First on-run-start hook (#3751): on the local warehouse, a build must hold the machine-wide build lock, so two builds
  never run at once. It raises while the hook compiles, which stops dbt before any model; a failing SQL hook would not
  (dbt runs the models anyway unless skip_nodes_if_on_run_start_fails is set).
  Only the dev target and the commands that write tables are checked. test, compile, ls, show and run-operation pass.
-#}
{% macro require_build_guard() -%}
{%- if execute and target.name == 'dev' and flags.WHICH in ('build', 'run', 'seed', 'snapshot')
       and env_var('DBT_BUILD_GUARD', '') != 'held' -%}
    {%- do exceptions.raise_compiler_error(
        "Only one dbt build may run at a time on this warehouse (#3751). From a checkout with the Python environment, run: "
        ~ "python -m hosting.dbt_guard -- " ~ flags.WHICH ~ " <the same options>. It waits for a build that is already "
        ~ "running. See web_docs/docs/development/dbt-warehouse-performance.md."
    ) -%}
{%- endif -%}
{%- endmacro %}
