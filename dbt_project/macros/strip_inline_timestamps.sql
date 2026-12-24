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


{% macro strip_quote_timestamps(column) -%}
{#- A quote cut from a stamped transcript, without the stamps (#5193). ts_headline can cut through a stamp, so a quote or
    one of its " … " parts may start with "0:04:18]" or end with "[0:04:18": both go too. Use only on a quote whose
    transcript has been cleaned, so the quote's words match the transcript again. -#}
btrim(regexp_replace(
    regexp_replace({{ column }}, '\s*\[?\d{1,2}:\d{2}(:\d{2})?\]\s*', ' ', 'g'),
    '\s*\[\d{1,2}:\d{2}(:\d{2})?\s*(?=( … |$))', '', 'g'
))
{%- endmacro %}

{% macro has_quote_timestamps(column) -%}
{#- True when a quote holds a caption stamp, whole or cut at either end. -#}
({{ column }} ~ '\d{1,2}:\d{2}(:\d{2})?\]|\[\d{1,2}:\d{2}(:\d{2})?\s*( … |$)')
{%- endmacro %}

{% macro topic_quote_stamp_sync() -%}
{#- #5193: post-hook of topic_transcript_link. Its quotes are cut once, so those cut before #4305 cleaned the LocalView
    transcripts still held the stamps and no longer matched their transcript (meeting_passage_speaker then finds no
    speaker). Only quotes whose served transcript no longer opens with stamps are touched. A no-op once all are clean. -#}
update {{ this }} t
set evidence_passage = {{ strip_quote_timestamps('t.evidence_passage') }}
from {{ ref('event_documents') }} d
where {{ has_quote_timestamps('t.evidence_passage') }}
  and d.video_id = t.video_id
  and d.document_type = 'transcript'
  and d.document_source = 'localview'
  and not {{ has_inline_timestamps('d.content') }}
{%- endmacro %}
