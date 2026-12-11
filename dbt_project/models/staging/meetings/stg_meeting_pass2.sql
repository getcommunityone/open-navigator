{{ config(materialized='view') }}

/*
    Staging (#3076): one Claude Pass 2 read of a meeting (#3042), typed. One row per (video_id, prompt_version, run_at),
    every report loaded, passed or not. is_latest_passed marks the one row per (video_id, prompt_version) the marts read:
    the newest report whose code checks passed. All JSON extraction is here; the arrays stay jsonb for the marts.
    Names are whole here (bronze keeps the source whole); the marts apply the privacy rules.
*/

select
    p.video_id::text                                                  as video_id,
    p.prompt_version::text                                            as prompt_version,
    p.run_at                                                          as run_at,
    p.passed                                                          as passed,
    (p.passed and row_number() over (
        partition by p.video_id, p.prompt_version, p.passed order by p.run_at desc
    ) = 1)                                                            as is_latest_passed,
    p.model::text                                                     as model,
    p.cost_usd::numeric(10, 5)                                        as cost_usd,
    p.transcript_id::text                                             as transcript_id,
    p.source_file::text                                               as source_file,
    nullif(trim(p.report #>> '{summary,title}'), '')::text            as summary_title,
    nullif(trim(p.report #>> '{summary,text}'), '')::text             as summary_text,
    nullif(trim(p.report #>> '{meeting,body_heard}'), '')::text       as body_heard,
    nullif(trim(p.report #>> '{meeting,place_heard}'), '')::text      as place_heard,
    (p.report #>> '{meeting,is_public_meeting}')::boolean             as is_public_meeting,
    nullif(p.report ->> 'turns', '')::integer                         as turn_count,
    coalesce(p.report -> 'items', '[]'::jsonb)                        as items,
    coalesce(p.report -> 'votes', '[]'::jsonb)                        as votes,
    coalesce(p.report -> 'outcomes', '{}'::jsonb)                     as outcomes,
    coalesce(p.report -> 'sides_kept', '[]'::jsonb)                   as sides_kept,
    coalesce(p.report -> 'flags', '[]'::jsonb)                        as flags,
    p.loaded_at                                                       as loaded_at
from {{ source('bronze', 'bronze_meeting_pass2') }} as p
