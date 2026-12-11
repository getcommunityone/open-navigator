{#-
    Helpers for the served speaker-turn transcript (meeting_reading_turn, #3090 part 2). They sit on the quote name filter
    (macros/meeting_reading_name_filter.sql, #3085) and are shared by the mart and its fixture test, so the test runs the
    same SQL the mart serves.
-#}

{#- The speaker role Pass 2 gave a turn, normalised: official, staff and public stay; a student stays 'student' so the
    mart can leave the turn out (AGENTS.md: never quote a student); anything else (blank, '-', S3, reporter, applicant,
    visitor) is 'unknown' and is treated as a private person. -#}
{% macro mr_turn_role(role_expr) -%}
(case
    when lower(trim(coalesce({{ role_expr }}, ''))) in ('official', 'staff', 'public', 'student')
        then lower(trim({{ role_expr }}))
    else 'unknown'
end)
{%- endmacro %}

{#- "First L." from a heard name when a first and a last name were heard and the first word is not a title; else null.
    A title and a surname ("Mayor Marks") gives null. The same rule meeting_reading_side uses for speaker_display. -#}
{% macro mr_first_last(heard_expr) -%}
(case
    when {{ heard_expr }} ~ '^\S+\s+\S+'
     and lower(split_part({{ heard_expr }}, ' ', 1)) not in (
        'mayor', 'councilman', 'councilwoman', 'councilmember', 'council', 'commissioner', 'chair',
        'chairman', 'chairwoman', 'chairperson', 'president', 'vice', 'director', 'dr', 'dr.', 'mr', 'mr.',
        'mrs', 'mrs.', 'ms', 'ms.', 'judge', 'sheriff', 'member', 'alderman', 'alderwoman', 'supervisor',
        'manager', 'attorney', 'clerk', 'chief', 'captain', 'sergeant', 'officer', 'superintendent',
        'representative', 'senator', 'rev', 'rev.', 'pastor', 'reverend'
     )
    then initcap(split_part({{ heard_expr }}, ' ', 1)) || ' '
         || upper(left(regexp_replace(trim({{ heard_expr }}), '^.*\s', ''), 1)) || '.'
end)
{%- endmacro %}

{#- True when a turn's (scrubbed, heard-name-cut) text must be held back. One call does what meeting_reading_side does
    with two: an official or staff turn may also hold the meeting's roster and heard official names (official_extra),
    anyone else's turn only the allowlist. -#}
{% macro mr_turn_text_unsafe(text_expr, is_official_expr, safe_words, official_extra, names, place_text) -%}
{{ mr_unsafe_capitals(
    text_expr,
    '(' ~ safe_words ~ ' || case when ' ~ is_official_expr ~ ' then ' ~ official_extra ~ ' else array[]::text[] end)',
    names,
    place_text,
    '(case when ' ~ is_official_expr ~ ' then ' ~ official_extra ~ ' end)'
) }}
{%- endmacro %}

{#- The turn text with the doubtful name words replaced by "[name]" (#3191), or null when it must be held back whole. Same
    arguments as mr_turn_text_unsafe. The redacted text is checked again with the same allowlist, and held back whole if
    it fails, so a served turn always passes the check a kept turn passes. -#}
{#- official_words, when given, is safe_words || official_extra already built per meeting: concatenating two large arrays
    for every token is what makes the scan slow. -#}
{% macro mr_turn_text_redact(text_expr, is_official_expr, safe_words, official_extra, names, place_text, official_words=none) -%}
{%- if official_words -%}
{%- set w = '(case when ' ~ is_official_expr ~ ' then ' ~ official_words ~ ' else ' ~ safe_words ~ ' end)' -%}
{%- else -%}
{%- set w = '(' ~ safe_words ~ ' || case when ' ~ is_official_expr ~ ' then ' ~ official_extra ~ ' else array[]::text[] end)' -%}
{%- endif -%}
{%- set nw = '(case when ' ~ is_official_expr ~ ' then ' ~ official_extra ~ ' end)' -%}
(select case
    when _r.t is null or _r.t = {{ text_expr }} then _r.t
    when {{ mr_unsafe_capitals('_r.t', w, names, place_text, nw) }} then null
    else _r.t
 end
 -- offset 0 keeps the planner from copying the whole redaction into every use of _r.t
 from (select {{ mr_redact_names(text_expr, w, names, place_text, nw) }} as t offset 0) as _r)
{%- endmacro %}
