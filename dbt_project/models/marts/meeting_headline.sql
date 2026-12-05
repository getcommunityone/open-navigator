{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'civic', 'meeting-browse', 'serving', 'meeting_headline'],
        contract={'enforced': true}
    )
}}

/*
    public.meeting_headline (#1846): the cheap headline tier (title, summary, up to 5 decisions) for
    meetings without a full analysis. One row per video_id, the latest prompt version, street
    addresses already stripped in stg_meeting_headline_ai. AI-generated: the UI labels it so.
*/

select
    video_id,
    title,
    summary,
    decisions,
    prompt_version,
    model,
    created_at
from {{ ref('stg_meeting_headline_ai') }}
