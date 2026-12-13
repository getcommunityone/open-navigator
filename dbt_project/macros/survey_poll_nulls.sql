{% macro survey_poll_nulls() %}
    {#- The poll columns of survey_area_estimate (#3444), null for a survey that is not a state poll. -#}
    null::text as pollster, null::text as question_text, null::text as population, null::date as field_start,
    null::date as field_end, null::text as favor_label, null::numeric as favor_pct, null::numeric as unsure_pct,
    null::text as poll_url
{% endmacro %}
