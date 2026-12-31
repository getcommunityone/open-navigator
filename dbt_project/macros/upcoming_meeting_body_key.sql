{# A body's name as a key: "Board of Appeals Hearing - 12/17/2026" and "Board of Appeals Hearing Meeting" are one body.
   Null when there is no name. Used by upcoming_meeting to count a meeting from two sources once (#4571, #5780). #}
{% macro upcoming_meeting_body_key(expr) -%}
nullif(trim(regexp_replace(regexp_replace(regexp_replace(
    lower({{ expr }}),
    '\s*[-–]?\s*\d{1,2}/\d{1,2}/\d{2,4}\s*$', ''),
    '[^a-z0-9]+', ' ', 'g'),
    '\s+meeting$', '')), '')
{%- endmacro %}
