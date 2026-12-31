{% macro city_match_key(expr) -%}
{#- normalize_jurisdiction_label_for_match for cities and towns, after the Census Bureau's long names for a city that
    runs one government with its county become the city's everyday name (#5943): "Nashville-Davidson metropolitan
    government (balance)" -> "nashville", "Macon-Bibb County" -> "macon", "Anchorage municipality" -> "anchorage",
    "Urban Honolulu" -> "honolulu". Only those forms are cut, so "Winston-Salem" and "Miami-Dade County" stay whole.
    The API does the same in Python: place_names() in api/routes/official_contacts.py. -#}
{%- set name = "lower(btrim(" ~ expr ~ "))" -%}
{{ normalize_jurisdiction_label_for_match(
    "case"
    ~ " when " ~ name ~ " ~ '(\\s(metropolitan|metro|consolidated|unified)(\\s+government)?(\\s*\\(balance\\))?|\\surban county)$'"
    ~ " or " ~ name ~ " ~ '^(macon-bibb county|anaconda-deer lodge county|hartsville/trousdale county|butte-silver bow(\\s*\\(balance\\))?)$'"
    ~ " then regexp_replace(" ~ name ~ ", '[-/,].*$', '')"
    ~ " when " ~ name ~ " = 'urban honolulu' then 'honolulu'"
    ~ " else regexp_replace(" ~ name ~ ", '\\s*(\\(balance\\)|\\smunicipality)$', '') end"
) }}
{%- endmacro %}
