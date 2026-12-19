{{
    config(
        materialized='table',
        indexes=[
          {'columns': ['content_tsv'], 'type': 'gin'},
          {'columns': ['event_meeting_document_id'], 'type': 'btree'}
        ],
        tags=['intermediate', 'meetings', 'documents', 'keyword-fts']
    )
}}

/*
intermediate.int_meeting_document_tail_chunk (#4655): overlapping 60,000-character
tsvector chunks for the tail of long meeting agenda/minutes PDFs (word_count >= 12,000).

WHY: Postgres tsvector caps lexeme positions at 16,383 words, so phraseto_tsquery (<->)
against event_meeting_document.content_tsv cannot match multi-word phrases past that
limit. Scanning multi-megabyte PDF bodies with ~* regexes took >25 minutes in
topic_document_link (#4636). Chunking only the tail (starting at char 30,000 with a
500-char overlap, covering dense numeric tables too) lets topic_document_link match
past word 16,383 with exact GIN-indexed phraseto_tsquery (<->) and English stemming
in seconds.

GRAIN: one row per (event_meeting_document_id, chunk_offset).
NOTE: word_count is a whitespace word count; very dense punctuation-delimited numeric
tables can emit >16,383 tsvector lexemes inside a single 60,000-char chunk or below
12,000 whitespace words.
*/

select
    md5(d.event_meeting_document_id || '|' || c.chunk_offset::text)::text as tail_chunk_id,
    d.event_meeting_document_id::text                                     as event_meeting_document_id,
    c.chunk_offset::integer                                               as chunk_offset,
    to_tsvector('english', substr(d.content, c.chunk_offset, 60000))      as content_tsv
from (
    select
        d.event_meeting_document_id,
        unnest(array[d.content]) as content
    from {{ ref('event_meeting_document') }} d
    where d.word_count >= 12000
      and d.state_code is not null
      and d.document_type in ('agenda', 'minutes')
) d
cross join lateral generate_series(30000, length(d.content), 59500) as c(chunk_offset)
