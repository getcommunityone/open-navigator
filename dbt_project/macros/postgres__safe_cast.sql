{# dbt reads a column's type from information_schema, where every array is just "ARRAY", and a unit test's rows are then cast
   to a type that doesn't exist. Our arrays in unit tests are text[] (#5889). Every other type is cast as dbt does it. #}
{% macro postgres__safe_cast(field, type) %}
    cast({{ field }} as {{ 'text[]' if type | string | upper == 'ARRAY' else type }})
{% endmacro %}
