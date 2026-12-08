{% macro event_documents_sync() -%}
{#-
    In-transaction post_hook for event_documents (#1496), after swap_guard_check(). It keeps an incremental
    event_documents equal to a full rebuild without rewriting the transcript text:

      1. Removals: rows whose video_id is no longer in int_event_documents__meta (the source view without its text):
         junk-gated channels, non-US, removed or tombstoned transcripts.
      2. Metadata: event_id and the denormalized fields (title, date, place, video_url, source) are refreshed from
         int_event_documents__meta where they differ. event.event_id is a volatile ROW_NUMBER() surrogate rebuilt every night,
         so this runs every time; it touches only rows that changed.
      3. Foreign key: when `event` is rebuilt, dbt drops its old table with CASCADE, which drops this table's FK to
         it. The FK is added back (and validated) if it is missing.

    On a full build all three are no-ops: the table was just built from the same view.
-#}
DELETE FROM {{ this }} d
WHERE NOT EXISTS (SELECT 1 FROM {{ ref('int_event_documents__meta') }} s WHERE s.video_id = d.video_id);

UPDATE {{ this }} d
SET event_id          = s.event_id,
    document_source   = s.transcript_source,
    event_title       = s.event_title,
    event_date        = s.event_date,
    jurisdiction_name = s.jurisdiction_name,
    jurisdiction_type = s.jurisdiction_type,
    state_code        = s.state_code,
    state             = s.state,
    city              = s.city,
    video_url         = s.video_url
FROM {{ ref('int_event_documents__meta') }} s
WHERE s.video_id = d.video_id
  AND (d.event_id, d.document_source, d.event_title, d.event_date, d.jurisdiction_name, d.jurisdiction_type,
       d.state_code, d.state, d.city, d.video_url)
      IS DISTINCT FROM
      (s.event_id, s.transcript_source, s.event_title, s.event_date, s.jurisdiction_name, s.jurisdiction_type,
       s.state_code, s.state, s.city, s.video_url);

DO $event_documents_fk$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = '{{ this }}'::regclass AND contype = 'f' AND confrelid = '{{ ref('event') }}'::regclass
    ) THEN
        EXECUTE 'ALTER TABLE {{ this }} ADD CONSTRAINT event_documents_event_id_fkey '
             || 'FOREIGN KEY (event_id) REFERENCES {{ ref('event') }} (event_id)';
    END IF;
END
$event_documents_fk$
{%- endmacro %}
