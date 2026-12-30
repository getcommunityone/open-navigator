{#- "Census tract 125.02" from an 11-digit tract id: how the place of a private home is said (#5560). The town is already on the
    page, so the county is left out. Friendlier names, and a block's bounding streets, come with #5636. -#}
{% macro home_area_name(tract_geoid) -%}
'Census tract ' || ltrim(substr({{ tract_geoid }}, 6, 4), '0')
    || case when substr({{ tract_geoid }}, 10, 2) <> '00' then '.' || substr({{ tract_geoid }}, 10, 2) else '' end
{%- endmacro %}
