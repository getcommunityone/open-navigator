{{
    config(
        materialized='table',
        indexes=[
            {'columns': ['video_id'], 'unique': True}
        ],
        tags=['intermediate', 'transcripts', 'speakers']
    )
}}

/*
    int_meeting_passage_speaker_input (#3900, follow-up to #3469 / #3771):
    One row per non-school-board recording (video_id) that has at least one
    meeting_speaker_intro row, carrying a clock-free MD5 input fingerprint across:
      - all meeting_speaker_intro fields (including speaker_display_name, speaker_kind,
        speaker_role, pattern_id, char_offset, confidence — so suppressions and name
        removals #1281 always change the hash)
      - all topic_transcript_link evidence passages for the recording
      - all data_center_meeting_mention excerpts for the recording
      - the chosen event_documents transcript metadata (id, length, created_at)
      - speaker_attribution_rules and speaker_attribution_version

    Reads no TOAST transcript content, so it builds in seconds and drives exact
    change detection for incremental meeting_passage_speaker builds.
*/

with

intro_by_video as (
    select
        i.video_id::text as video_id,
        md5(
            string_agg(
                concat_ws(
                    '|',
                    i.meeting_speaker_intro_id,
                    coalesce(i.char_offset::text, ''),
                    coalesce(i.confidence::text, ''),
                    coalesce(i.pattern_id, ''),
                    coalesce(i.speaker_kind, ''),
                    coalesce(i.speaker_display_name, ''),
                    coalesce(i.speaker_role, '')
                ),
                E'\n'
                order by i.meeting_speaker_intro_id
            )
        ) as intro_hash
    from {{ ref('meeting_speaker_intro') }} as i
    where i.video_id is not null
      and i.video_id not in (select video_id from {{ ref('int_school_board_recording') }})
    group by i.video_id
),

topic_by_video as (
    select
        l.video_id::text as video_id,
        md5(
            string_agg(
                concat_ws('|', l.topic_transcript_link_id, l.evidence_passage),
                E'\n'
                order by l.topic_transcript_link_id
            )
        ) as topic_hash
    from {{ ref('topic_transcript_link') }} as l
    where l.evidence_passage is not null
      and l.video_id in (select video_id from intro_by_video)
    group by l.video_id
),

dc_by_video as (
    select
        m.video_id::text as video_id,
        md5(
            string_agg(
                concat_ws('|', m.data_center_meeting_mention_id, m.evidence),
                E'\n'
                order by m.data_center_meeting_mention_id
            )
        ) as dc_hash
    from {{ ref('data_center_meeting_mention') }} as m
    where m.evidence is not null
      and m.video_id in (select video_id from intro_by_video)
    group by m.video_id
),

doc_by_video as (
    select distinct on (d.video_id)
        d.video_id::text as video_id,
        md5(
            concat_ws(
                '|',
                coalesce(d.event_document_id::text, ''),
                coalesce(d.content_length::text, ''),
                coalesce(d.created_at::text, '')
            )
        ) as doc_hash
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and d.content is not null
      and d.video_id in (select video_id from intro_by_video)
    order by d.video_id, d.content_length desc nulls last, d.event_document_id
),

rules_sig as (
    select
        md5(
            coalesce(
                string_agg(
                    concat_ws('|', r.rule_key, r.attribution_method, r.attribution_confidence::text),
                    E'\n'
                    order by r.rule_key
                ),
                ''
            )
        ) as rules_hash
    from {{ ref('speaker_attribution_rules') }} as r
)

select
    iv.video_id::text as video_id,
    md5(
        concat_ws(
            '|',
            '{{ var("speaker_attribution_version") }}',
            iv.intro_hash,
            coalesce(tv.topic_hash, ''),
            coalesce(dv.dc_hash, ''),
            coalesce(doc.doc_hash, ''),
            rs.rules_hash
        )
    )::text as input_hash
from intro_by_video as iv
left join topic_by_video as tv on tv.video_id = iv.video_id
left join dc_by_video as dv on dv.video_id = iv.video_id
left join doc_by_video as doc on doc.video_id = iv.video_id
cross join rules_sig as rs
