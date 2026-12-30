{#-
    is_copy_candidate(source_id) (#5700): a recording that can be another copy of a meeting we hold from YouTube: a YouTube video,
    or an archive.org one ('ia:<identifier>'). Read by the models that compare such recordings (int_meeting_copy__youtube and
    the ones it reads). A platform's captions and Open Publica's meetings have other rules (meeting_source_map).
-#}
{% macro is_copy_candidate(source_id) -%}
({{ source_id }} !~ ':' or {{ source_id }} like 'ia:%')
{%- endmacro %}
