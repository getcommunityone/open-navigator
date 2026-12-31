{#- A place name to compare by, however it is written: "SAINT LOUIS", "St. Louis" -> saintlouis; "Mt Olive" -> mountolive (#5825). -#}
{% macro place_name_key(name) -%}
regexp_replace(
    regexp_replace(
        regexp_replace(
            regexp_replace(lower({{ name }}), '\mst\M\.?', 'saint', 'g'),
            '\mmt\M\.?', 'mount', 'g'),
        '\mft\M\.?', 'fort', 'g'),
    '[^a-z0-9]', '', 'g')
{%- endmacro %}
