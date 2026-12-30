{{
    config(
        materialized='incremental',
        incremental_strategy='append',
        on_schema_change='fail',
        tags=['intermediate', 'transcripts', 'meeting_key'],
        indexes=[{'columns': ['video_id'], 'unique': True}]
    )
}}

/*
    A small sample of the word runs of each YouTube or archive.org transcript (#3010, #5700), so two transcripts can be
    compared without reading either again.

    GRAIN: one row per video_id, only for videos of a government that has another video dated within 3 days. PK: video_id.
    runs = the transcript's 6-word runs (lower-case letters and digits), hashed, one in 16 kept. The hash itself chooses,
    so two copies keep the same runs, and a clip keeps the runs of its part of the full meeting.

    INCREMENTAL: a run reads at most youtube_fingerprint_batch videos not read yet, newest meeting first. A transcript is
    read once: one replaced later keeps its first fingerprint. About 57 ms each (600 timed on 2026-12-23), so the first
    160,000 take about 2.5 hours, run in batches, and a night's new ones seconds. No LLM.
*/

with recorded as (
    select r.video_id, r.jurisdiction_id, r.meeting_date
    from {{ ref('int_recorded_meeting') }} as r
    where {{ is_copy_candidate('r.video_id') }} and r.jurisdiction_id is not null and r.meeting_date is not null
),

-- The days since the government's previous and next video: 3 or fewer means there is something to compare with.
spaced as (
    select
        video_id,
        meeting_date,
        meeting_date - lag(meeting_date) over w  as days_before,
        lead(meeting_date) over w - meeting_date as days_after
    from recorded
    window w as (partition by jurisdiction_id order by meeting_date, video_id)
),

wanted as materialized (
    select s.video_id
    from spaced as s
    where (s.days_before <= 3 or s.days_after <= 3)
      and exists (
          select 1 from {{ ref('event_documents') }} as d
          where d.video_id = s.video_id and d.document_type = 'transcript' and d.content is not null
      )
    {% if is_incremental() %}
      and not exists (select 1 from {{ this }} as t where t.video_id = s.video_id)
    {% endif %}
    order by s.meeting_date desc, s.video_id
    limit {{ var('youtube_fingerprint_batch', 5000) | int }}
)

select
    w.video_id::text                          as video_id,
    f.words::integer                          as words,
    coalesce(f.runs, '{}')::integer[]         as runs,
    now()::timestamptz                        as fingerprinted_at
from wanted as w
cross join lateral (
    select d.content
    from {{ ref('event_documents') }} as d
    where d.video_id = w.video_id and d.document_type = 'transcript' and d.content is not null
    order by d.content_length desc nulls last
    limit 1
) as doc
cross join lateral (
    select
        max(run.ord) as words,
        array_agg(distinct ((run.h / 16) % 2147483647)::integer) filter (where run.h % 16 = 0) as runs
    from (
        -- A polynomial over six word hashes, kept under 2^40 so bigint never overflows.
        select
            h.ord,
            ((((((((((h.w & 1099511627775) * 1000003 + lead(h.w, 1) over p) & 1099511627775) * 1000003
                + lead(h.w, 2) over p) & 1099511627775) * 1000003 + lead(h.w, 3) over p) & 1099511627775) * 1000003
                + lead(h.w, 4) over p) & 1099511627775) * 1000003 + lead(h.w, 5) over p) & 1099511627775 as h
        from (
            select u.ord, hashtext(u.word)::bigint as w
            from unnest(string_to_array(
                btrim(regexp_replace(lower(doc.content), '[^a-z0-9]+', ' ', 'g')), ' '
            )) with ordinality as u (word, ord)
        ) as h
        window p as (order by h.ord)
    ) as run
) as f
