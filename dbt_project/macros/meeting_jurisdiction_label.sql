{#-
    Meeting place labels -> jurisdictions name keys (#3472).

    A meeting's free-text place comes in many shapes: "City of Vader, Washington",
    "Platteville, WI", "sherborn_ma", "Dover-Sherborn Regional School District". These
    macros clean the PLACE part of such a label (the state suffix is split off by the
    caller, which knows the state list) so it compares with jurisdictions.name.

    Apply meeting_jurisdiction_label_key to BOTH sides of a comparison (the label and
    jurisdictions.name).

    Why not normalize_jurisdiction_label_for_match: its patterns are written with doubled
    backslashes ('of\\s+', '\\s+(city|town...)$', 'st\\.'), which Postgres reads (with
    standard_conforming_strings on) as a literal backslash, so its "City of", trailing
    city/town/county and "St." rules never fire. It also feeds int_jurisdictions, the
    website matchers and the contact/person bridges, so fixing it moves their matches too;
    that fix is #3504. This macro uses single backslashes, as Postgres expects.
-#}

{% macro meeting_jurisdiction_label_key(expr) -%}
nullif(
    btrim(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(
        lower(btrim(replace({{ expr }}, '_', ' '))),
        -- St. / St -> saint
        '(^|[^a-z])st\.?\s+', '\1saint ', 'g'),
        -- "X Regional School District" -> "X School District" (MA lists most regional districts without the word)
        '\s+regional(\s+(school|public))', '\1', 'g'),
        -- leading "City of" / "Town of" / "County of" ...
        '^(city|town|village|borough|county|township|parish)\s+of\s+', '', 'g'),
        -- punctuation (hyphens, commas, parentheses) -> space
        '[^a-z0-9]+', ' ', 'g'),
        -- trailing kind of government: "vader city", "north reading town", "pickens county"
        '\s+(city|town|village|borough|county|township|parish|charter township)$', '', 'g'),
        '\s+', ' ', 'g'),
        '^\s+|\s+$', '', 'g')),
    ''
)
{%- endmacro %}

{% macro meeting_jurisdiction_label_type_hint(expr) -%}
{#- The kind of government a label names, when it says so: county, school_district,
    city (city / village / borough) or town (town / township). NULL when the label
    names no kind ("Sherborn", "Tuscaloosa"). -#}
case
    when {{ expr }} ~* '(^|[^a-z])(county|parish)([^a-z]|$)'                then 'county'
    when {{ expr }} ~* '(^|[^a-z])(schools?|school district)([^a-z]|$)'     then 'school_district'
    when {{ expr }} ~* '(^|[^a-z])(city|village|borough)([^a-z]|$)'         then 'city'
    when {{ expr }} ~* '(^|[^a-z])(town|township)([^a-z]|$)'                then 'town'
end
{%- endmacro %}
