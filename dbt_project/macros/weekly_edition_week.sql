{% macro weekly_edition_last_week() %}
{#-
    #3511: the Monday of the last full week an edition can be published for. Weeks run Monday to Sunday, so on
    Monday 14 December 2026 this is 7 December (the week of 7-13 December); on Sunday 13 December it is still
    30 November. var edition_as_of (an ISO date) replaces today, for tests and back-dated local runs.
-#}
{%- set as_of = var('edition_as_of', none) -%}
{%- if as_of -%}
(date_trunc('week', '{{ as_of }}'::date)::date - 7)
{%- else -%}
(date_trunc('week', current_date)::date - 7)
{%- endif -%}
{% endmacro %}
