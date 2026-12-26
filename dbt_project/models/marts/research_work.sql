{{ config(materialized='table', tags=['research', 'serving']) }}

/*
    One row per paper, dataset, codebook or research group CommunityOne uses or cites (#4762), from the hand-checked
    research_work_seed. Only works with at least one use are served. Decision record:
    web_docs/docs/development/research-and-partners.md.
*/

select
    w.research_work_id::text as research_work_id,
    w.title::text            as title,
    w.work_type::text        as work_type,
    w.year::integer          as year,
    w.venue::text            as venue,
    w.doi::text              as doi,
    w.url::text              as url,
    w.license::text          as license
from {{ ref('research_work_seed') }} as w
where exists (
    select 1 from {{ ref('research_work_use_seed') }} as u where u.research_work_id = w.research_work_id
)
