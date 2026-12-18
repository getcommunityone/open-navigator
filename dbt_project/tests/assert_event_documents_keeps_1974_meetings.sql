{{ config(severity='error', tags=['event_documents', 'transcripts', 'regression']) }}

/*
#1974: four real US government meetings were dropped from event_documents on the
December 5 2026 rebuild (proxy junk gate over-dropped videos absent from
event_youtube_with_jurisdiction for non-junk reasons). These video_ids must
always be served; a row here means a rebuild lost them again.

Pattern mirrors assert_suiteone_archive_documents_are_served.sql.
*/

select v.video_id
from (values
    ('FmMdDqbWyQs'),  -- Albany OR City Council 2026-11-18
    ('Fvksyr0c__s'),  -- Kootenai County ID Commissioners 2021-07-06
    ('kIA2XXeU-cE'),  -- Akron OH Committee Meetings 2021-09-20
    ('yIaUCus30rQ')   -- Alva OK City Council 2021-11-15
) as v(video_id)
where not exists (
    select 1 from {{ ref('event_documents') }} d where d.video_id = v.video_id
)
