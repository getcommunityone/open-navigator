{{
    config(
        materialized='table',
        indexes=[
          {'columns': ["topic_id", "state_code"], 'type': 'btree'},
          {'columns': ["video_id"], 'type': 'btree'},
          {'columns': ["meeting_id"], 'type': 'btree'},
          {'columns': ["topic_id", "event_date"], 'type': 'btree'}
        ],
        tags=['marts', 'civic', 'meeting-browse', 'topic', 'openpublica'],
        contract={'enforced': true}
    )
}}

/*
public.topic_summary_link (#3265) — curated TOPIC <-> Open Publica meeting links that exist ONLY because Open
Publica's stored meeting summary names the topic. Rows are the links topic_transcript_link does not have.

KEPT APART ON PURPOSE: topic_transcript_link feeds shares, trends (topic meetings / recorded meetings) and maps.
Summary links would give Open Publica meetings a second chance to match and inflate shares where Open Publica
covers a place (CLAUDE.md "Trends Are Shares"). So this table is for topic MEETING LISTS only: never count it in a
share, a trend or a map. Column names and types match topic_transcript_link so the API can UNION them.

evidence_passage is cut from the summary without its public-comment sections (see int_openpublica_summary__topic);
NULL when the topic only appears there. n_keyword_hits = distinct topic phrases found in the summary.
No start_seconds column: a summary has no timings.

GRAIN: one row per (topic_id, video_id), video_id = 'openpublica:' || meeting_id. Only meetings whose place
resolves to a state_code. PK topic_summary_link_id = md5(topic_id|video_id).
FK: topic_id -> civicsearch_topic; meeting_id -> meeting_openpublica.
*/

select
    md5(l.topic_id::text || '|' || l.video_id)::text   as topic_summary_link_id,
    l.topic_id::integer                                 as topic_id,
    l.video_id::text                                    as video_id,
    l.meeting_id::text                                  as meeting_id,
    m.title::text                                       as event_title,
    m.meeting_date::date                                as event_date,
    m.state_code::text                                  as state_code,
    m.state_name::text                                  as state,
    case when m.jurisdiction_type in ('city', 'town') then m.jurisdiction_name end::text as city,
    m.jurisdiction_name::text                           as jurisdiction_name,
    coalesce(m.video_url, m.openpublica_url)::text      as video_url,
    l.n_phrase_hits::integer                            as n_keyword_hits,
    l.evidence_passage::text                            as evidence_passage
from {{ ref('int_openpublica_summary__topic') }} l
join {{ ref('meeting_openpublica') }} m
    on m.meeting_id = l.meeting_id
where m.state_code is not null
