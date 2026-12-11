{#
    The Pass 2 "which report do the marts read" rule (#3260): among a meeting's passed reports, the newest wins across
    every prompt_version, so a pass2-v2 sides re-read replaces the pass2-v1 read of the same meeting. Ties on run_at
    break on prompt_version, then loaded_at, so exactly one row per video_id is ever flagged.
    Use inside a select that has the columns video_id, passed, run_at, prompt_version, loaded_at (alias optional).
#}
{% macro pass2_is_latest_passed(alias='') -%}
{%- set a = (alias ~ '.') if alias else '' -%}
({{ a }}passed and row_number() over (
    partition by {{ a }}video_id, {{ a }}passed
    order by {{ a }}run_at desc, {{ a }}prompt_version desc, {{ a }}loaded_at desc
) = 1)
{%- endmacro %}
