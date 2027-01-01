{#-
    Body member roles and roster name keys (#1443). SQL twin of packages/ingestion/src/ingestion/governance/roles.py;
    pytest pins the Python on real roster titles and names. Change both together.
-#}

{#- The first body_role_rule (by priority) whose pattern matches the normalized title. -#}
{% macro body_role(title) -%}
coalesce((
    select _brr.role
    from {{ ref('body_role_rule') }} as _brr
    where btrim(regexp_replace(regexp_replace(lower(coalesce({{ title }}, '')), '[^a-z0-9 -]+', ' ', 'g'), ' +', ' ', 'g'))
          ~ _brr.pattern
    order by _brr.priority, _brr.rule_id
    limit 1
), 'member')
{%- endmacro %}

{#- "first last" for exact roster matching: suffixes, honorifics and middle initials dropped. -#}
{% macro person_name_key(name) -%}
(
    select case when array_length(_pnw.words, 1) >= 2 then _pnw.words[1] || ' ' || _pnw.words[array_length(_pnw.words, 1)] end
    from (
        select array(
            select _pnk.word
            from unnest(string_to_array(
                btrim(regexp_replace(regexp_replace(btrim(regexp_replace(regexp_replace(
                    replace(replace(lower(coalesce({{ name }}, '')), '''', ''), '’', ''),
                    '[^a-z ]+', ' ', 'g'), ' +', ' ', 'g')),
                    '(^| )(jr|sr|ii|iii|iv|dr|mr|mrs|ms|hon|honorable|rev)(?= |$)', ' ', 'g'), ' +', ' ', 'g')),
                ' ')) with ordinality as _pnk(word, o)
            where length(_pnk.word) > 1
            order by _pnk.o
        ) as words
    ) as _pnw
)
{%- endmacro %}

{#- #5152: does this title hold a seat on the place's own governing body (council, select board, town commission, village
    trustees)? Officials data also lists staff, judges and members of other boards. A title that fits no seat pattern is
    false: it is left out, never guessed. Someone who holds a seat and a staff post in one title is left out too. -#}
{% macro holds_governing_seat(title) -%}
{%- set key = "btrim(regexp_replace(lower(coalesce(" ~ title ~ ", '')), '[^a-z0-9]+', ' ', 'g'))" -%}
{%- set part = "( (place|position|pos|district|dist|ward|seat|precinct|at large|no|number|[0-9]).*)?$" -%}
(
    {{ key }} ~ '^((city|town|village) )?((vice|deputy|acting|interim) )?mayor( |$)|(^| )council ?(member|man|woman|person|or|lor)s?( |$)|^((city|town|village|common|municipal) )?council( (president|chair|vice|pro tem).*)?$|^((city|town|village) )?council{{ part }}|(^| )alder(man|woman|men|person|or)( |$)|(^| )select ?(board|man|woman|men|person)( |$)|^((city|town|village) )?commissioner{{ part }}|^(village|town) trustee( |$)|^village president( |$)|^town supervisor$'
    and {{ key }} !~ '^mayor s |(^| )(secretary|clerk|attorney|assistant|asst|aide|manager|liaison|director|administrator|coordinator|chief|judge|court|library|committee|staff|office|specialist|analyst|treasurer|marshal|area|appointed by)( |$)'
)
{%- endmacro %}

{#- #6014: a council seat by kind of government. A city or town uses holds_governing_seat; a county's board and a school
    board have titles of their own. A title that fits no pattern is false. Leave the mayor out with is_mayor_title. -#}
{% macro holds_council_seat(title, kind) -%}
(case {{ kind }}
    when 'county' then {{ title }} ~* '^(county )?(commissioner|supervisor|council|legislator|police juror|freeholder)'
        and {{ title }} !~* 'clerk|attorney|administrator|staff|assistant'
    when 'school_district' then {{ title }} ~* '^(school )?board|trustee|^(vice[- ]?)?president|^member|^school (director|commissioner)'
        and {{ title }} !~* 'superintendent|administrator|staff|assistant to'
    -- San Jose and Sacramento list a council member as "District 1" and nothing more
    else {{ holds_governing_seat(title) }} or {{ title }} ~* '^(council )?(district|ward) [0-9]+$'
end)
{%- endmacro %}
