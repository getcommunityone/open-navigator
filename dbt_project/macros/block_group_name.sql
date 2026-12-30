{#- "Block Group 2, Census Tract 125.02" from a 12-digit block group id: how the place of a private home is said (#5560). -#}
{% macro block_group_name(geoid) -%}
'Block Group ' || substr({{ geoid }}, 12, 1) || ', Census Tract ' || ltrim(substr({{ geoid }}, 6, 4), '0')
    || case when substr({{ geoid }}, 10, 2) <> '00' then '.' || substr({{ geoid }}, 10, 2) else '' end
{%- endmacro %}
