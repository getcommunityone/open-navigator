{#- "Census block group 2, tract 125.02" from a 12-digit block group id: how the place of a private home is said (#5560).
    The town is already on the page, so the county is left out. -#}
{% macro block_group_name(geoid) -%}
'Census block group ' || substr({{ geoid }}, 12, 1) || ', tract ' || ltrim(substr({{ geoid }}, 6, 4), '0')
    || case when substr({{ geoid }}, 10, 2) <> '00' then '.' || substr({{ geoid }}, 10, 2) else '' end
{%- endmacro %}
