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

{#- The mark a place, business or project phrase becomes while the name scan reads a turn (#3357). The digits matter: the
    scan ends a run and a name chain at a digit, and a word before one is not a safe sentence opener, so nothing beside
    the phrase gets easier to serve. -#}
{% macro mr_phrase_mark() -%}('0' || chr(57360) || '0'){%- endmacro %}

{#- The regex that finds a turn's own phrases (phrase_alt: int_meeting_reading_turn_phrase.phrase_alt). A phrase counts
    only where it stands alone: not next to another capitalised word ("Bob Johnson Park" is no "Johnson Park"; an opener
    such as "The" or "At" is fine), not after a number (a home address: "9999 Fox Run Trail"), and not where a person is being introduced ("my name is Susan Park", "my neighbor",
    "Mr."). -#}
{% macro mr_phrase_regex(phrase_alt) -%}
{%- set before -%}(?<!\m(?!(?:The|A|An|At|In|On|And|For|From|To|Of|Our|Your|This|That|These|So|But|Or|Near|By|With|Then|Like|Um|Uh|Over|Across|Is|Was|Will|If|When|Where|As|We|It|Both|What|Because|Behind|Inside|Outside|Around|Along)\M)[[:upper:]][[:alpha:]''’.-]*\s+)(?<![[:alnum:]''’-])(?<![0-9][.,]?\s+)(?<!\m(?:[Nn]ame\s+is|[Nn]ame\s+was|[Nn]ame(?:''|’)s|I\s+am|I(?:''|’)m|[Tt]his\s+is|[Nn]eighbou?rs?|[Ff]riend|[Ss]on|[Dd]aughter|[Hh]usband|[Ww]ife|[Mm]other|[Ff]ather|[Bb]rother|[Ss]ister|[Mm]iss|[Mm]rs?\.?|[Mm]s\.?|[Dd]r\.?)\s+){%- endset -%}
{%- set after -%}(?![[:alnum:]-])(?!\s+(?!I\M)[[:upper:]]){%- endset -%}
('{{ before }}(' || {{ phrase_alt }} || '){{ after }}')
{%- endmacro %}

{#- text_expr with the turn's phrases set aside as mr_phrase_mark() (phrase_alt null: unchanged). A text that already
    holds the mark is returned unchanged, so a mark always stands for a phrase. -#}
{% macro mr_hide_phrases(text_expr, phrase_alt) -%}
(case
    when {{ phrase_alt }} is null or position(chr(57360) in {{ text_expr }}) > 0 then {{ text_expr }}
    else regexp_replace({{ text_expr }}, {{ mr_phrase_regex(phrase_alt) }}, {{ mr_phrase_mark() }}, 'g')
end)
{%- endmacro %}

{#- The scanned text with the phrases back in their places, in the order text_expr has them. Null (held back) when the
    scan returned null or a mark went missing. -#}
{% macro mr_show_phrases(scanned_expr, text_expr, phrase_alt) -%}
(case
    when {{ phrase_alt }} is null or position(chr(57360) in {{ text_expr }}) > 0 then {{ scanned_expr }}
    else (
        select case
            when cardinality(_p.found) = cardinality(_p.parts) - 1 then (
                select string_agg(_u.part || coalesce(_p.found[_u.i], ''), '' order by _u.i)
                from unnest(_p.parts) with ordinality as _u(part, i)
            )
        end
        from (
            select
                string_to_array({{ scanned_expr }}, {{ mr_phrase_mark() }}) as parts,
                array(
                    select _m.t[1]
                    from regexp_matches({{ text_expr }}, {{ mr_phrase_regex(phrase_alt) }}, 'g') with ordinality as _m(t, i)
                    order by _m.i
                ) as found
        ) as _p
    )
end)
{%- endmacro %}
