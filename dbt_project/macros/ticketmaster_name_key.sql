{#- A name compared loosely (#4556): lower case, punctuation as spaces, spaces collapsed, a leading "the" dropped. -#}
{% macro ticketmaster_name_key(expr) -%}
regexp_replace(btrim(regexp_replace(lower(coalesce({{ expr }}, '')), '[^a-z0-9]+', ' ', 'g')), '^the ', '')
{%- endmacro %}
