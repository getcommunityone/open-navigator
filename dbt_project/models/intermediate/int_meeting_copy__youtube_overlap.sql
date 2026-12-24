{{
    config(
        materialized='incremental',
        incremental_strategy='append',
        on_schema_change='fail',
        tags=['intermediate', 'transcripts', 'meeting_key'],
        pre_hook=["set local work_mem = '512MB'"],
        indexes=[
            {'columns': ['short_id', 'long_id'], 'unique': True},
            {'columns': ['long_id']}
        ]
    )
}}

/*
    How much of one YouTube transcript is also in another of the same government within 3 days, whatever their titles
    (#3010): the evidence for the same_words rule of int_meeting_copy__youtube.

    GRAIN: one row per pair with a score of at least 0.20. PK: (short_id, long_id).
      short_id / long_id = the video with fewer / more sampled runs (int_youtube_transcript_fingerprint).
    score = shared runs / the shorter one's runs, so a clip scores as high as a full copy.

    Measured 2026-12-23 on 490,109 pairs: on one day, 5,801 pairs #3272 had not merged score 0.60 or more, 636 score
    0.40 to 0.60 and 457 score 0.20 to 0.40.

    INCREMENTAL: only pairs with a video fingerprinted since the last pair was scored. No LLM.
*/

with recorded as materialized (
    select r.video_id, r.jurisdiction_id, r.meeting_date, f.runs, cardinality(f.runs) as n, f.fingerprinted_at
    from {{ ref('int_recorded_meeting') }} as r
    join {{ ref('int_youtube_transcript_fingerprint') }} as f on f.video_id = r.video_id
    where cardinality(f.runs) > 0
),

dated as (
    select
        *,
        {% if is_incremental() %}
        fingerprinted_at > (select coalesce(max(t.scored_at), '-infinity') from {{ this }} as t)
        {% else %}
        true
        {% endif %} as is_fresh
    from recorded
),

-- Fresh videos against every video. A pair of two fresh videos would come twice, so it is taken from one side.
pair as (
    select
        case when (a.n, a.video_id) < (b.n, b.video_id) then a.video_id else b.video_id end as short_id,
        case when (a.n, a.video_id) < (b.n, b.video_id) then b.video_id else a.video_id end as long_id,
        least(a.n, b.n)    as short_runs,
        greatest(a.n, b.n) as long_runs,
        (select count(*) from (select unnest(a.runs) intersect select unnest(b.runs)) as x) as shared_runs
    from dated as a
    join dated as b
        on b.jurisdiction_id = a.jurisdiction_id
       and b.meeting_date between a.meeting_date - 3 and a.meeting_date + 3
       and b.video_id <> a.video_id
    where a.is_fresh and (a.video_id < b.video_id or not b.is_fresh)
)

select
    p.short_id::text                                             as short_id,
    p.long_id::text                                              as long_id,
    p.short_runs::integer                                        as short_runs,
    p.long_runs::integer                                         as long_runs,
    p.shared_runs::integer                                       as shared_runs,
    round(p.shared_runs::numeric / p.short_runs, 4)::numeric     as score,
    now()::timestamptz                                           as scored_at
from pair as p
where p.shared_runs >= 0.20 * p.short_runs
{% if is_incremental() %}
  and not exists (select 1 from {{ this }} as t where t.short_id = p.short_id and t.long_id = p.long_id)
{% endif %}
