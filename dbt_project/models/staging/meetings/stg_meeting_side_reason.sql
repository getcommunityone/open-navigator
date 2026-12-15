{{ config(materialized='view') }}

/*
    Staging (#3566): the side-reason tags, one row per (meeting_reading_side_id, reason_rank) from each side's latest tag
    (newest tagged_at; a later list or classifier version supersedes an earlier one). The classifier already checked the
    slugs and the evidence; this only extracts the JSON (CLAUDE.md: JSONB extraction in dbt).

    tag JSON (llm.claude.side_reasons.build_tag): {"reasons": [{"rank", "kind", "reason_id", "reason_slug", "other_text",
    "off_topic_slug", "evidence_quote", "evidence_turn_id", "evidence_start_seconds"}], "speaker_check": str}
*/

with latest as (
    select b.*,
           row_number() over (partition by b.meeting_reading_side_id order by b.tagged_at desc, b.loaded_at desc) as n
    from {{ source('bronze', 'bronze_meeting_side_reason') }} as b
)

select
    l.meeting_reading_side_id::text                               as meeting_reading_side_id,
    l.video_id::text                                              as video_id,
    l.proposition_slug::text                                      as proposition_slug,
    l.side::text                                                  as side,
    coalesce((r.value ->> 'rank')::integer, r.n::integer)         as reason_rank,
    r.value ->> 'kind'                                            as reason_kind,
    nullif(r.value ->> 'reason_id', '')                           as reason_id,
    nullif(r.value ->> 'other_text', '')                          as other_text,
    nullif(r.value ->> 'off_topic_slug', '')                      as off_topic_slug,
    nullif(r.value ->> 'evidence_quote', '')                      as evidence_quote,
    nullif(r.value ->> 'evidence_turn_id', '')                    as evidence_turn_id,
    nullif(r.value ->> 'evidence_start_seconds', '')::integer     as evidence_start_seconds,
    coalesce(nullif(l.tag ->> 'speaker_check', ''), 'unclear')    as speaker_check,
    l.list_version::integer                                       as list_version,
    l.classifier_version::text                                    as classifier_version,
    l.model::text                                                 as model,
    l.tagged_at::timestamptz                                      as tagged_at,
    l.loaded_at::timestamptz                                      as loaded_at
from latest as l
cross join lateral jsonb_array_elements(coalesce(l.tag -> 'reasons', '[]'::jsonb)) with ordinality as r(value, n)
where l.n = 1
