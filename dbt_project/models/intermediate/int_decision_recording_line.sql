{{
    config(
        materialized='table',
        tags=['intermediate', 'clips'],
        indexes=[{'columns': ['video_id', 'line_no'], 'unique': True}]
    )
}}

/*
    The timed words of each recording with a decision's discussion window (#5989), for int_decision_spoken_start.

    GRAIN: one row per caption line with words and a time. PK: (video_id, line_no), line_no counting from 1 in time order.
    A recording whose transcript has no times has no row. Where a recording has several transcripts, the one with the most
    lines. The words are as captioned, names included: internal, never published or served.
*/

with recording as (
    select distinct m.video_id::text as video_id
    from {{ ref('stg_decision_media_anchor') }} as a
    inner join {{ ref('event_meeting') }} as m on m.event_meeting_id = a.analysis_id
    where a.window_start_seconds is not null
),

-- The captions are opened only after the join: opening them in the where clause would unpack every recording's (4 GB).
transcript as (
    select distinct on (t.video_id) t.video_id, t.segments
    from (
        select
            r.video_id,
            d.event_document_id,
            case when jsonb_typeof(d.segments) = 'array' then d.segments else '[]'::jsonb end as segments
        from recording as r
        inner join {{ ref('event_documents') }} as d on d.video_id = r.video_id
        where d.document_type = 'transcript' and d.segments is not null
    ) as t
    order by t.video_id, jsonb_array_length(t.segments) desc, t.event_document_id
),

cue as (
    select
        t.video_id,
        s.ord,
        {{ safe_nonnegative_double("coalesce(s.line ->> 'start', s.line ->> 's')") }} as start_seconds,
        coalesce(s.line ->> 'text', s.line ->> 't')                                   as cue_text
    from transcript as t
    cross join lateral jsonb_array_elements(t.segments) with ordinality as s(line, ord)
)

select
    video_id,
    row_number() over (partition by video_id order by start_seconds, ord)::integer as line_no,
    start_seconds::numeric(12, 3)                                                  as start_seconds,
    cue_text
from cue
where start_seconds is not null and nullif(btrim(cue_text), '') is not null
