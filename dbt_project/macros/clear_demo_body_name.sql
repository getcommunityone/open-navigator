{#-
  clear_demo_body_name(): post_hook for event_meeting (#5549).
  A leftover "Tuscaloosa" demo label in body_name put one city's name beside another city's meeting. The rule is the one
  the jurisdiction column has had since #593: the label goes when neither the meeting's place nor its city is Tuscaloosa.
  event_meeting is append-only and refresh_meeting_to_best_model() copies body_name onto stored rows, so the rule runs on
  the table, after that hook, and not in the model's select.
-#}
{% macro clear_demo_body_name() -%}
update {{ this }} m
set body_name = null
where m.body_name ~* 'tuscaloosa'
  and coalesce(m.jurisdiction_name, '') !~* 'tuscaloosa'
  and coalesce(m.city, '') !~* 'tuscaloosa'
{%- endmacro %}
