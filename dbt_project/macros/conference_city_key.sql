{% macro conference_city_key(column) %}
    {#- Place name folded for matching a conference city to jurisdictions: lower-case; "St."/"Saint" and "Ft."/"Fort"
        folded; a Census suffix ("city", "(balance)", "-Davidson metropolitan government") dropped. Applied to both
        sides, so "Boise" meets "Boise City" and "Indianapolis" meets "Indianapolis city (balance)". -#}
    regexp_replace(
        regexp_replace(regexp_replace(lower(trim({{ column }})), '^st\.? ', 'saint '), '^ft\.? ', 'fort '),
        '(-davidson metropolitan government)?( (city|town|village|borough))?( \(balance\))?$', '')
{% endmacro %}
