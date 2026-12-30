{#-
    meeting_name_words (#5714): the words of a meeting's or file's name that say which board it is, as an array: lower
    case, no plural "s", without dates, numbers and the words every board shares ("city", "board", "regular", "meeting").
    Two names of the same body type are the same board only when they share one of these ("Budget Committee" and "Budget
    and Finance Committee" share "budget"). An empty array means the name says nothing about the board.
-#}
{#- meeting_name_all_words keeps the shared words too ("regular", "evening"), to tell two sittings of one board apart. -#}
{% macro meeting_name_all_words(expr) -%}
array(
    select distinct w.word
    from regexp_split_to_table(lower(coalesce({{ expr }}, '')), '[^a-z]+') as w(word)
    where length(w.word) > 2
      and w.word !~ '^(the|and|for|with|via|from|about|city|town|village|county|agenda|minutes|meeting|video|audio|event|name|date|open|only|windows|media|player|jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|sep|sept|september|oct|october|nov|november|dec|december)$'
)
{%- endmacro %}

{% macro meeting_name_words(expr) -%}
array(
    select distinct regexp_replace(w.word, 's$', '')
    from regexp_split_to_table(lower(coalesce({{ expr }}, '')), '[^a-z]+') as w(word)
    where length(w.word) > 2
      and regexp_replace(w.word, 's$', '') !~ ('^(' ||
        'the|and|for|with|via|from|about|city|town|township|village|borough|county|parish|state|municipal|community|public|local|joint|' ||
        'board|commission|commissioner|committee|council|authority|advisory|member|department|office|government|' ||
        'meeting|hearing|session|regular|special|called|emergency|virtual|hybrid|live|livestream|stream|zoom|webex|video|audio|recording|' ||
        'agenda|minute|packet|draft|final|approved|amended|revised|part|work|workshop|study|executive|closed|open|' ||
        'jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|sep|sept|september|oct|october|nov|november|dec|december|' ||
        'monday|tuesday|wednesday|thursday|friday|saturday|sunday|morning|afternoon|evening|night|pdf|html|com|www|https?' || ')$')
)
{%- endmacro %}

{#- The kind of board inside a body type: a zoning appeals board, a historic board and a design board are all
    "planning_zoning", and a youth council is not the city council. Two names must have the same kinds. -#}
{% macro meeting_name_kinds(expr) -%}
concat_ws('+',
    case when {{ expr }} ~* '(appeal|adjustment|\mzba\M|variance|hearing (officer|examiner))' then 'appeals' end,
    case when {{ expr }} ~* '(historic|preservation|landmark|heritage)' then 'historic' end,
    case when {{ expr }} ~* '(architect|design review|appearance)' then 'design' end,
    case when {{ expr }} ~* '\m(youth|teen|student|junior)\M' then 'youth' end,
    case when {{ expr }} ~* '(council on|\marts?\M|aging|seniors?\M|tourism|librar|airport|cemetery|veterans?)' then 'other' end,
    case when {{ expr }} ~* '(sub-?committee|advisory|task force|working group)' then 'sub' end,
    -- "City Council Policy Committee" is not the city council
    case when regexp_replace({{ expr }}, '(committee of the whole|(school|township|democratic|whole) committee)', '', 'gi') ~* '\mcommittee\M' then 'committee' end
)
{%- endmacro %}

{#- work, special or plain: which of two sittings of one board on one day a name means. -#}
{% macro meeting_name_sitting(expr) -%}
case
    when {{ expr }} ~* '(work|study|workshop|briefing|agenda|pre|pre-)[ -]?(session|shop|meeting|review)|post[ -]?agenda|workshop|work shop|briefing|committee of the whole|caucus' then 'work'
    when {{ expr }} ~* '(special|emergency|called|budget hearing|retreat|executive|closed)|(?<!and |& )public hearing (on|for|regarding)\M' then 'special'
    else 'plain'
end
{%- endmacro %}
