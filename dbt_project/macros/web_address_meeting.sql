{#-
    What a file's web address says about a meeting (#5880): the agendas and minutes archive.org saved have no title, only an
    address, so the date and the board are read from its last parts. Used by int_web_archive_meeting_document.

    web_address_words(part): one part of an address (a file or folder name) as words: percent codes and "+" become
    spaces, the file ending goes, and words written together are parted ("PCMinutes_030625.pdf" -> "PC Minutes_ 030625").
    Biloxi's "agendaspecreg" and "agendasm" are its council's special meetings: we opened one of each (2026-12-31).
-#}
{% macro web_address_words(part) -%}
regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(
    coalesce({{ part }}, ''),
    '%25(?=[0-9a-f]{2})', '%', 'gi'),
    '%26', '&', 'g'),
    '%27', '''', 'g'),
    '%[0-9a-f]{2}|[+]', ' ', 'gi'),
    '([.](pdf|docx?|rtf|odt|html?|aspx?|php))+$|[-_]?pdf[-_ ]*$|[-_]docx?$', '', 'i'),
    '([a-z])([A-Z])|([A-Z])([A-Z][a-z]{2})|([0-9])([A-Z][a-z]{2})', '\1\3\5 \2\4\6', 'g'),
    '([a-z0-9])(agenda|minutes|packet|(?<!sub)(council|commission|committee))', '\1 \2', 'gi'),
    '(agenda)(sub|subpost|post|packet|only)(?![a-z])', '\1 \2', 'gi'),
    '(agenda)(spec|specreg|sm)(?![a-z])', '\1 special', 'gi'),
    '([a-z])([0-9])', '\1 \2', 'gi')
{%- endmacro %}


{#-
    The dates written in {{ text }}, each once. Read: 2026-01-05, 2026_0105, 20260105, 1-5-2026, 5.14.25, 01052026, 010526,
    "January 5 2026", "Jan. 5th, 2026".
      * Numbers in a row ("1_8-26-24") are read three at a time, and three make a date only when the same mark stands between
        them: a copy number, an item number or a second day has another ("05.21_-_05.23" names no year, so no date).
      * More than one way to read a row gives more than one date, which the caller takes as none ("05-12-25-2025").
      * Numbers after a month's name are its days, never a month: "July 8-9 2024", "December 2021 (1)-3".
      * A two-digit year followed by a whole one is a day ("June 24-25-2015"), so it is no date.
      * "102025" is October 2025 or 10/20/25: six digits whose middle is 20 are no date.
      * The day something was approved, posted or revised is not the meeting's ("approved 1-20-26").
      * A time of day is not a date ("7_30_00_PM").
    is_file: a folder that is six bare digits is a number ("/DocumentCenter/View/100126/"), a file name may be a date.
-#}
{% macro web_address_dates(text, is_file=true) -%}
{%- set months = '(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*' -%}
{%- set month_before = '(^|[^a-z])(jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|june?|july?|aug(ust)?|sept?(ember)?|oct(ober)?|nov(ember)?|dec(ember)?)[-_. 0-9]*' -%}
{%- set year = '((?:19|20)[0-9]{2}|[0-9]{2}(?![-_., ]+(?:19|20)[0-9]{2}))' -%}
array(
    select distinct make_date(p.y, p.m, 1) + (p.d - 1)
    from (
        select regexp_replace(regexp_replace(lower({{ text }}),
            '[0-9]{1,2}[-_:. ][0-9]{2}([-_:. ][0-9]{2})?[-_ ]?[ap]m(?![a-z])', ' ', 'g'),
            '(approved|adopted|posted|revised|updated|uploaded|amended|signed|rev)[-_. ]*(on[-_. ]+)?(?=[0-9]{1,4}[-_. ]?[0-9]{1,2}[-_. ]?[0-9]{2})[-_.0-9 ]+', ' ', 'g') as t
    ) as s
    cross join lateral (
        select x[1]::int as y, x[2]::int as m, x[3]::int as d
        from regexp_matches(s.t, '(?<![0-9])((?:19|20)[0-9]{2})[-_. ]?([01][0-9])([0-3][0-9])(?![0-9])', 'g') as x
        union all
        select r.y, r.m, r.d
        from regexp_matches(s.t, '(?<!{{ month_before }})(?<![0-9])([0-9]{1,4}(?:[-_. ]+[0-9]{1,4}){2,})(?![0-9])', 'g') as x
        cross join lateral (
            select regexp_split_to_array(x[1], '[^0-9]+') as n, regexp_split_to_array(x[1], '[0-9]+') as mark
        ) as g
        cross join lateral generate_series(1, cardinality(g.n) - 2) as i
        cross join lateral (
            select g.n[i]::int as y, g.n[i + 1]::int as m, g.n[i + 2]::int as d
            where g.n[i] ~ '^(19|20)[0-9]{2}$' and length(g.n[i + 1]) <= 2 and length(g.n[i + 2]) <= 2
            union all
            select {{ _whole_year('g.n[i + 2]') }}, g.n[i]::int, g.n[i + 1]::int
            where g.n[i + 2] ~ '^((19|20)[0-9]{2}|[0-9]{2})$' and length(g.n[i]) <= 2 and length(g.n[i + 1]) <= 2
            union all
            -- "10-24-25-2015" may be two days of 2015
            select g.n[i + 3]::int, g.n[i]::int, g.n[i + 1]::int
            where g.n[i + 3] ~ '^(19|20)[0-9]{2}$' and length(g.n[i + 2]) = 2 and length(g.n[i]) <= 2 and length(g.n[i + 1]) <= 2
        ) as r
        where cardinality(g.n) = 3 or left(g.mark[i + 1], 1) = left(g.mark[i + 2], 1)
        union all
        select x[3]::int, x[1]::int, x[2]::int
        from regexp_matches(s.t, '(?<![0-9])([01][0-9])([0-3][0-9])((?:19|20)[0-9]{2})(?![0-9])', 'g') as x
        {%- if is_file %}
        union all
        select 2000 + x[3]::int, x[1]::int, x[2]::int
        from regexp_matches(s.t, '(?<![0-9])([01][0-9])([0-3][0-9])([0-9]{2})(?![0-9])', 'g') as x
        where x[2] <> '20'
        {%- endif %}
        union all
        select {{ _whole_year('x[3]') }}, array_position(array['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec'], x[1]), x[2]::int
        from regexp_matches(s.t, '(?<![a-z]){{ months }}[-_. ]*([0-3]?[0-9])(?:st|nd|rd|th)?[-_., ]+{{ year }}(?![0-9])', 'g') as x
    ) as p
    where p.y between 2000 and extract(year from current_date)::int + 1 and p.m between 1 and 12 and p.d between 1 and 31
      and (p.d <= 28 or extract(month from make_date(p.y, least(greatest(p.m, 1), 12), 1) + (p.d - 1)) = p.m)
)
{%- endmacro %}

{% macro _whole_year(part) -%}
(case when length({{ part }}) = 2 then 2000 + {{ part }}::int else {{ part }}::int end)
{%- endmacro %}

{#- How many different days are named by month, with or without a year ("April 9 and April 29 2025" is two). -#}
{% macro web_address_month_days(text) -%}
(
    select count(distinct x[1] || x[2]::int)
    from regexp_matches(lower({{ text }}), '(?<![a-z])(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[-_. ]*([0-3]?[0-9])(?![0-9])', 'g') as x
)
{%- endmacro %}

{#- The same words without dates, times and marks: "City Council 1-5-2026_Agenda" -> "City Council Agenda". -#}
{% macro web_address_name(text) -%}
btrim(regexp_replace(regexp_replace(regexp_replace(regexp_replace(
    {{ text }},
    '(?<![a-z])(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)(uary|ruary|ch|il|e|y|ust|t|tember|ober|ember)?[-_. ]*[0-9]{1,2}(st|nd|rd|th)?(?![0-9a-z])[-_., ]*((19|20)[0-9]{2})?', ' ', 'gi'),
    '(?<![a-z])(mon|tues?|wed(nes)?|thu(rs?)?|fri|sat(ur)?|sun)(day)?(?![a-z])', ' ', 'gi'),
    '(?<![a-z0-9])(?=[0-9a-f ]*[0-9] ?[a-f]+ ?[0-9])[0-9a-f]{8,}(?![a-z])|[0-9]+((st|nd|rd|th|am|pm)(?![a-z]))?', ' ', 'gi'),
    '[^[:alnum:]&'']+', ' ', 'g'))
{%- endmacro %}

{#- A file's name with nothing but its letters and digits, without its ending and the words for a redacted copy, so
    "PB-Agenda-Packet-11-17-26-REDACTED.pdf" and "PB-Agenda-Packet-11-17-26.pdf" have one key. -#}
{% macro web_address_file_key(part) -%}
regexp_replace(regexp_replace(regexp_replace(lower({{ web_address_words(part) }}),
    '[-_. ](pdf|docx?)?([-_. ]?[0-9]+x[0-9]+)?[.](jpe?g|png|gif)$', '', 'i'),
    'redact(ed|ions?)?[-_ ]*[0-9]?(?![0-9])', '', 'g'),
    '[^a-z0-9]+', '', 'g')
{%- endmacro %}
