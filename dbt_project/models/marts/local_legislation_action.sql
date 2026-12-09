/*
    gold.local_legislation_action: each time a local ordinance or resolution came up at a meeting (#2827, #2829).

    GRAIN: one row per item per source row (a vote item in Open Publica's summary, or one event_bill row).
    PK   : local_legislation_action_id (md5 of local_legislation_id | source | source_row_id)
    FK   : local_legislation_id -> local_legislation; meeting_id -> meeting_openpublica; event_meeting_id -> event_meeting
    Design: web_docs/docs/development/legislative-item-model.md
*/

select
    md5(m.local_legislation_id || '|' || m.source || '|' || m.source_row_id)  as local_legislation_action_id,
    m.local_legislation_id::text                                             as local_legislation_id,
    m.source::text                                                            as source,
    m.source_row_id::text                                                     as source_row_id,
    m.meeting_id::text                                                        as meeting_id,
    m.event_meeting_id::integer                                               as event_meeting_id,
    m.meeting_date::date                                                      as meeting_date,
    m.action::text                                                            as action,
    m.yes_count::integer                                                      as yes_count,
    m.no_count::integer                                                       as no_count,
    m.action_text::text                                                       as action_text
from {{ ref('int_local_legislation__mention') }} m
