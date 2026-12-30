{{
    config(
        materialized='table',
        tags=['intermediate', 'clips'],
        indexes=[{'columns': ['video_id'], 'unique': True}]
    )
}}

/*
    Where the captions of a recording stop (#5591), so a clip that starts after them can be held out of decision_clip.

    GRAIN: one row per video_id with timed captions, for the recordings a clip can come from: those with a discussion
           window (stg_decision_media_anchor). Reading the captions of every recording would unpack 4 GB for nothing.
    PK   : video_id.

    last_caption_seconds is when the last caption with words in it starts. A recording whose transcript has no times has
    no row: we can't tell where its words are.

    A caption's start is under `start`, or under `s` in the slimmer rows of the `neon` target (event_documents), as
    api/routes/meetings.py reads them.
*/

with recording as (
    select distinct m.video_id
    from {{ ref('stg_decision_media_anchor') }} as a
    inner join {{ ref('event_meeting') }} as m on m.event_meeting_id = a.analysis_id
    where a.window_start_seconds is not null
),

caption as (
    select
        d.video_id,
        coalesce(s.line ->> 'start', s.line ->> 's') as start_text
    from recording as r
    inner join {{ ref('event_documents') }} as d on d.video_id = r.video_id
    cross join lateral jsonb_array_elements(
        case when jsonb_typeof(d.segments) = 'array' then d.segments else '[]'::jsonb end
    ) as s(line)
    where d.document_type = 'transcript'
      and d.segments is not null
      and nullif(btrim(coalesce(s.line ->> 'text', s.line ->> 't')), '') is not null
)

select
    video_id::text                                                   as video_id,
    max({{ safe_nonnegative_double('start_text') }})::numeric(12, 3) as last_caption_seconds
from caption
where {{ safe_nonnegative_double('start_text') }} is not null
group by video_id
