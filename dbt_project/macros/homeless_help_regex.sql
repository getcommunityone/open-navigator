{#-
    Words that mark a passage as talking about homelessness or help for people without homes
    (#2317): homeless/homelessness, unhoused, unsheltered, encampment(s), shelter(s), food
    pantry/bank, soup kitchen, warming/cooling center. Used by int_homeless_transcript__passage
    and place_meeting_mention (for the words near a named place). Postgres ARE, case-insensitive (~*).
-#}
{% macro homeless_help_regex() -%}
\m(homeless\w*|unhoused|unsheltered|encampments?|shelters?|food (pantry|pantries|banks?)|soup kitchens?|(warming|cooling) (centers?|stations?))\M
{%- endmacro %}
