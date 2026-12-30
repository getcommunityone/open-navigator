{#-
    canceled_meeting_title_regex (#5716): a title that says its meeting is off, for Postgres "!~*". "Canceled" or
    "cancelled" anywhere, or "cancellation" written as a notice ("Cancellation - City Council", "Notice of
    Cancellation", "Planning Commission - Cancellation"). A meeting about a cancellation ("Requests for Cancellation of
    Taxes", "subject to cancellation") is still on.
    Used by place_platform_meeting and upcoming_meeting.
-#}

{% macro canceled_meeting_title_regex() -%}
(^|[^a-z])cancel+ed([^a-z]|$)|^[^a-z0-9]*cancel+ation|notice( *:| +of)? +(meeting +)?cancel+ation|cancel+ation +(notice|of +(the +)?meeting)|meeting +cancel+ation|(?<!subject to )cancel+ation[^a-z0-9]*$
{%- endmacro %}
