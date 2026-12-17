{% macro inline_timestamp_regex() -%}
\[\d{1,2}:\d{2}(:\d{2})?\]
{%- endmacro %}

{% macro has_inline_timestamps(column) -%}
{#- True when the text opens with caption time stamps (#4305). Only the first 256 characters are read, so a long
    transcript isn't pulled out of TOAST just to be tested. -#}
(substr({{ column }}, 1, 256) ~ '{{ inline_timestamp_regex() }}')
{%- endmacro %}

{% macro strip_inline_timestamps(column) -%}
{#- The text without the "[H:MM:SS]" stamps LocalView v27 puts at the start of every caption line (#4305). A stamp sits
    in the middle of a sentence, so it split names and phrases in two: "a dental [0:04:20] provider service agreement".
    Each stamp and the white space around it becomes one space.

    Only a text that opens with stamps is touched, so a bracketed time in an ordinary text stays. "[7:30 p.m.]" is never
    a stamp. Bronze keeps the text as it came. Same rule as core_lib.text.strip_inline_timestamps (Python). -#}
(case when {{ has_inline_timestamps(column) }}
      then btrim(regexp_replace({{ column }}, '\s*{{ inline_timestamp_regex() }}\s*', ' ', 'g'))
      else {{ column }} end)
{%- endmacro %}
