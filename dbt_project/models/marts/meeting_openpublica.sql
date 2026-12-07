/*
    public.meeting_openpublica — Open Publica's meetings, attached to our jurisdictions (#2190, story #2186).

    GRAIN: one row per Open Publica meeting_id.

    summary is Open Publica's AI-written markdown: the site labels it as theirs, links openpublica_url (their
    citation rule: title, date and link), and the API runs it through serve-time name redaction (#1468) before
    showing it. Transcripts are not stored; the API fetches transcript_url on first view.

    in_our_archive is true when the same YouTube recording is also one of our analysed meetings
    (event_meeting.video_id); our_event_meeting_id is that meeting, so each page links to the other. Open Publica's
    transcript and summary are shown for those meetings too (owner, 2026-12-06): they add to our own analysis.

    PK : meeting_id
    FK : jurisdiction_id -> jurisdictions (null when the government has no match)
*/

with

m as (
    select * from {{ ref('stg_openpublica__meetings') }}
),

xw as (
    select * from {{ ref('openpublica_jurisdiction_crosswalk') }}
),

ours as (
    select distinct on (video_id) video_id, event_meeting_id
    from {{ ref('event_meeting') }}
    where video_id is not null
    order by video_id, event_meeting_id
)

select
    m.meeting_id::text                          as meeting_id,
    m.government_id::text                       as government_id,
    xw.jurisdiction_id::text                    as jurisdiction_id,
    coalesce(j.name, regexp_replace(xw.government_name, ',[^,]*$', ''))::text as jurisdiction_name,
    j.jurisdiction_type::text                   as jurisdiction_type,
    xw.state_code::text                         as state_code,
    xw.state_name::text                         as state_name,
    m.title::text                               as title,
    m.meeting_date::date                        as meeting_date,
    m.duration_seconds::double precision        as duration_seconds,
    m.body_name::text                           as body_name,
    m.summary::text                             as summary,
    m.topics                                    as topics,
    m.video_id::text                            as video_id,
    m.source_url::text                          as source_url,
    m.video_url::text                           as video_url,
    m.thumbnail_url::text                       as thumbnail_url,
    m.transcript_url::text                      as transcript_url,
    m.openpublica_url::text                     as openpublica_url,
    (ours.video_id is not null)::boolean        as in_our_archive,
    ours.event_meeting_id::bigint               as our_event_meeting_id,
    m.ingested_at::timestamptz                  as ingested_at
from m
left join xw on xw.government_id = m.government_id
left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = xw.jurisdiction_id
left join ours on ours.video_id = m.video_id
