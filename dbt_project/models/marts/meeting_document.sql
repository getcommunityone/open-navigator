{{ config(
    materialized='table',
    tags=['marts', 'meetings', 'documents'],
    pre_hook=["{{ bootstrap_loader_bronze('bronze_meeting_document', 'meeting_document') }}"],
    post_hook=["{{ guard_no_shrink() }}"]
) }}

/*
    public.meeting_document — parsed official agenda/minutes content (#619).
    One row per (jurisdiction_jid, meeting_date, doc_kind). Distinct from
    event_meeting_document, which is the scraped PDF link mart. The API joins this
    table to a decision on event_meeting_id. Grain and served columns stay as they
    were when a Python loader wrote the table. The pre-hook lands bronze first.
*/

select
    jurisdiction_jid::text as jurisdiction_jid,
    meeting_date::date as meeting_date,
    doc_kind::text as doc_kind,
    meeting_body::text as meeting_body,
    agenda_items::jsonb as agenda_items,
    motions::jsonb as motions,
    recorded_votes::jsonb as recorded_votes,
    continuances::jsonb as continuances,
    legislation_numbers::jsonb as legislation_numbers,
    source_urls::jsonb as source_urls,
    updated_at::timestamp as updated_at,
    event_meeting_id::integer as event_meeting_id
from {{ source('bronze', 'bronze_meeting_document') }}
