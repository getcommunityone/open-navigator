{% macro keyword_scan_batch(scan_log, video_column) %}
{#-
    #4582: the first run after the video scan log (int_transcript_keyword_scan, #2620) came in has to scan every
    transcript, and on the local warehouse that spills past temp_file_limit (5 GB). var keyword_scan_batch (an
    integer) limits a run to that many unscanned videos, newest transcript first, so the latest meetings get their
    topics first and each run stays small. int_transcript_keyword_topic (which scans them) and
    int_transcript_keyword_scan (which logs them) call this with the same log, in the same run, before the log changes,
    so both pick the same videos. Unset (the default) means every unscanned video, as before.

        dbt run --select int_transcript_keyword_topic int_transcript_keyword_scan --vars '{keyword_scan_batch: 30000}'

    Repeat until a run finds nothing to scan, then build the models downstream once.
-#}
{%- set batch = var('keyword_scan_batch', none) -%}
{%- if batch is not none %}
and {{ video_column }} in (
    select b.video_id
    from {{ ref('event_documents') }} b
    where b.document_type = 'transcript'
      and b.video_id is not null
      and b.content_tsv is not null
      and not exists (
          select 1 from {{ scan_log }} sl
          where sl.video_id = b.video_id and sl.doc_created_at >= b.created_at
            and sl.content_length = b.content_length
      )
    group by b.video_id
    order by max(b.created_at) desc, b.video_id
    limit {{ batch | int }}
)
{%- endif %}
{% endmacro %}
