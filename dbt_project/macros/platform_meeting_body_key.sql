{#-
    platform_meeting_body_key (#4605): the key that says two platform listings name the same body, so a place's list
    shows one meeting once (place_platform_meeting, step 1, and its singular test). Letters and digits only, case folded,
    after dropping what differs between two listings of one meeting:
      * a Granicus field prefix ("Name, ", "Event, ", "Meeting, ", "Date, ");
      * times ("6:30 PM") and dates ("2026-12-04", "12-08-2026", "Oct 6, 2026");
      * the joining words "on" and "at", and "@".
    So "Board Workshop on 2026-12-04 9:00 AM" (Granicus) and "Board Workshop" (Legistar) share a key. An empty key means
    the listing names no body: it is its own meeting.
-#}

{% macro platform_meeting_body_key(expr) -%}
lower(regexp_replace(
    regexp_replace(
        regexp_replace(
            regexp_replace(
                regexp_replace(coalesce({{ expr }}, ''), '^\s*(name|event|meeting|date)\s*,\s*', '', 'i'),
                '\d{1,2}:\d{2}\s*([ap]\.?\s?m\.?)?', ' ', 'gi'),
            '(\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4})|((jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(st|nd|rd|th)?,?\s+\d{4})', ' ', 'gi'),
        '\m(on|at)\M|@', ' ', 'gi'),
    '[^a-zA-Z0-9]+', '', 'g'))
{%- endmacro %}
