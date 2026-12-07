{#
    The date a meeting's own opening states (#2271): "I call this meeting to order on November 5th, 2026",
    "welcome to the city council meeting for Monday, November sixteenth, twenty twenty-six".

    Only a date said in a meeting context counts ("call ... to order", "welcome to", "meeting / session / hearing /
    workshop of | for | on | held"), within the first SPOKEN_DATE_WINDOW characters, so "approve the minutes of
    September 21st" later on is not read as the meeting's date. The gap between the context and the month may not
    contain a digit or end a sentence, so it can't skip past another date.

    A caption can mishear a date, so this is evidence, not truth: models combine it with other sources and a
    confidence (see meeting_openpublica, meeting_date_review).

    spoken_date_match(text)          -> text[]: {month, day, year} as said (day/year may be words), or null
    spoken_date_from_match(r)        -> date, or null when the words don't make a real date
    spoken_weekday_for_match(text, r)-> the weekday said right before that date ("Monday"), lower case, or null
#}

{% macro _spoken_date_window() %}2500{% endmacro %}

{% macro spoken_date_match(text_expr) %}
regexp_match(
    left({{ text_expr }}, {{ _spoken_date_window() }}),
    '(?i)(?:call(?:ed|ing)?\s+(?:this|the|our|tonight''s)?\s*(?:[a-z]+\s+){0,6}to\s+order|welcome(?:\s+you)?\s+to|(?:meeting|session|hearing|workshop)\s+(?:of|for|on|held))[^.?!0-9]{0,80}\m(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2}|(?:twenty|thirty)[- ](?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth)|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|thirtieth)(?:st|nd|rd|th)?,?\s+(20\d\d|twenty\s+(?:twenty|nineteen|eighteen|seventeen|sixteen|fifteen|fourteen|thirteen|twelve|eleven|ten)(?:[- ](?:one|two|three|four|five|six|seven|eight|nine))?)'
)
{% endmacro %}

{% macro spoken_date_from_match(r) %}
(
    select case
        when p.m is not null and p.d is not null and p.y between 1990 and 2035
             and p.d between 1 and extract(day from (make_date(p.y, p.m, 1) + interval '1 month - 1 day'))::int
        then make_date(p.y, p.m, p.d)
    end
    from (
        select
            array_position(
                array['january','february','march','april','may','june','july','august','september','october',
                      'november','december'],
                lower(({{ r }})[1])
            ) as m,
            case
                when ({{ r }})[2] ~ '^\d{1,2}$' then ({{ r }})[2]::int
                else (case when lower(({{ r }})[2]) ~ '^twenty[- ]' then 20
                           when lower(({{ r }})[2]) ~ '^thirty[- ]' then 30 else 0 end)
                     + coalesce(
                         array_position(
                             array['first','second','third','fourth','fifth','sixth','seventh','eighth','ninth',
                                   'tenth','eleventh','twelfth','thirteenth','fourteenth','fifteenth','sixteenth',
                                   'seventeenth','eighteenth','nineteenth','twentieth'],
                             regexp_replace(lower(({{ r }})[2]), '^(twenty|thirty)[- ]', '')
                         ),
                         case when lower(({{ r }})[2]) = 'thirtieth' then 30 end
                     )
            end as d,
            case
                when ({{ r }})[3] ~ '^\d{4}$' then ({{ r }})[3]::int
                else 2000
                     + 9 + array_position(
                         array['ten','eleven','twelve','thirteen','fourteen','fifteen','sixteen','seventeen',
                               'eighteen','nineteen','twenty'],
                         split_part(regexp_replace(lower(({{ r }})[3]), '[- ]+', ' ', 'g'), ' ', 2)
                     )
                     + coalesce(
                         array_position(
                             array['one','two','three','four','five','six','seven','eight','nine'],
                             nullif(split_part(regexp_replace(lower(({{ r }})[3]), '[- ]+', ' ', 'g'), ' ', 3), '')
                         ),
                         0
                     )
            end as y
    ) as p
)
{% endmacro %}

{% macro spoken_weekday_for_match(text_expr, r) %}
lower(substring(
    left({{ text_expr }}, {{ _spoken_date_window() }})
    from '(?i)(monday|tuesday|wednesday|thursday|friday|saturday|sunday),?\s+' || ({{ r }})[1] || '\s+' || ({{ r }})[2]
))
{% endmacro %}
