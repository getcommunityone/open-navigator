{% macro names_a_person(expr) -%}
{#- False where a source writes an empty seat or a body in the name field: "Position Vacant", "Janesville City Council" (#5943). -#}
({{ expr }} !~* '\y(vacant|vacancy)\y|\y(city|town|village) council$')
{%- endmacro %}
