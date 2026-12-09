/*
    #2785: PRIVATE name map — the full name of each Open Publica public-comment speaker, keyed to
    gold.openpublica_meeting_comment. Bronze keeps what the source gives (owner, 2026-12-07, #2313); privacy applies
    where data is served, and this table is never served (not in publish_public_serving). The site shows private
    people only as "First L." (gold.openpublica_meeting_comment.speaker_display).

    GRAIN: one row per public-comment bullet whose speaker is a person.
    PK   : openpublica_meeting_comment_id
*/

select
    s.openpublica_meeting_comment_id::text  as openpublica_meeting_comment_id,
    s.meeting_id::text                      as meeting_id,
    s.speaker_name::text                    as speaker_name,
    s.speaker_role::text                    as speaker_role,
    s.is_official::boolean                  as is_official,
    'openpublica_summary'::text             as source
from {{ ref('int_openpublica_comment__speaker') }} s
where s.is_person
  and s.speaker_name is not null
