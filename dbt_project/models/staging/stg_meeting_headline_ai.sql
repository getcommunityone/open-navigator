{{ config(materialized='view', tags=['staging', 'meeting_headline']) }}

/*
    Headline tier (#1832) typed from bronze.bronze_meeting_headline_ai, latest prompt_version per
    video_id (by created_at). Grain: one row per video_id.

    #1846 privacy: house-number street addresses are stripped from title, summary and each
    decision's headline here (macro strip_street_address), so nothing downstream sees them.
*/

with ranked as (
    select
        trim(video_id)::text   as video_id,
        prompt_version::text   as prompt_version,
        model::text            as model,
        title,
        summary,
        decisions,
        created_at::timestamptz as created_at,
        row_number() over (
            partition by trim(video_id)
            order by created_at desc, prompt_version desc
        ) as rn
    from {{ source('bronze', 'bronze_meeting_headline_ai') }}
    where nullif(trim(video_id), '') is not null
)

select
    video_id,
    prompt_version,
    model,
    {{ strip_street_address('title') }}::text   as title,
    {{ strip_street_address('summary') }}::text as summary,
    case
        when jsonb_typeof(decisions) = 'array' then (
            select coalesce(jsonb_agg(
                jsonb_set(d.elem, '{headline}',
                    to_jsonb(coalesce({{ strip_street_address("d.elem ->> 'headline'") }}, '')))
                order by d.ord), '[]'::jsonb)
            from jsonb_array_elements(decisions) with ordinality as d(elem, ord)
        )
        else '[]'::jsonb
    end as decisions,
    created_at
from ranked
where rn = 1
