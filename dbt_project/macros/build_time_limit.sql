{#-
  A time limit on every model's queries (#3697): nothing used to stop a query whose plan had gone wrong, and one ran for
  more than 9 hours, blocking other builds. This is the project-wide pre-hook (dbt_project.yml), so Postgres cancels the
  query with "canceling statement due to statement timeout" and dbt reports the model as failed.

  The limit is per statement and local to the model's transaction. Project hooks run before a model's own, so a model
  that needs longer raises it: pre_hook=["set local statement_timeout = '3h'"].
  For one run: --vars '{statement_timeout: 2h}' (it doesn't change a model that sets its own).
-#}
{% macro build_time_limit() -%}
{%- if model.config.materialized not in ('view', 'ephemeral') -%}
set local statement_timeout = '{{ var("statement_timeout", "60min") }}'
{%- endif -%}
{%- endmacro %}
