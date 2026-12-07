{{ config(tags=['data_quality', 'meetings', 'documents'], severity='error') }}

-- Every archived Tuscaloosa SuiteOne document stays in event_meeting_document.
-- Their bronze rows were lost in the 2026-11-30 drop and the SuiteOne portal is dead
-- (#394, #442), so bronze_suiteone_document_snapshot_20261206 is the only copy left; a
-- rebuild that loses them would publish the loss to Neon. This test is error severity,
-- so the nightly crawl stops before publishing (nightly-crawl step 4).
-- Returns each archived document the mart no longer serves.

select
    s.event_meeting_document_id,
    s.jurisdiction_id,
    s.document_type,
    s.doc_date,
    s.document_url
from {{ source('bronze', 'bronze_suiteone_document_snapshot_20261206') }} s
where not exists (
    select 1
    from {{ ref('event_meeting_document') }} d
    where d.event_meeting_document_id = s.event_meeting_document_id
)
