{#- #6019: a land-use decision's recorded outcome as approved, denied or neither (null). A planning commission's
    recommendation counts as its decision, whichever way it went. Examples: tests/assert_land_use_request_outcome_examples.sql -#}
{% macro land_use_request_outcome(outcome) -%}
case
    when lower({{ outcome }}) ~ '^(approved|adopted|granted|recommended (for )?approv)' then 'approved'
    when lower({{ outcome }}) ~ '^(denied|failed|rejected|did not|recommended (for )?(denial|disapprov))' then 'denied'
end
{%- endmacro %}
