{% macro last_name_key(expr) -%}
{#- The last name of a full name, lower case, without a suffix: "Walter Maddox" and "Walt Maddox" -> "maddox",
    "James D. Stewart, Jr." -> "stewart" (#5943). Compare it only inside one seat of one place. -#}
regexp_replace(regexp_replace(lower(btrim({{ expr }})), '[,\s]+(jr|sr|ii|iii|iv)\.?$', ''), '^.*\s', '')
{%- endmacro %}
