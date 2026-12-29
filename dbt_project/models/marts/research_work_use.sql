{{ config(materialized='table', tags=['research', 'serving']) }}

/* One row per way we use a research work: data we load, a method we follow, or a work we cite (#4762). */

select
    u.research_work_use_id::text as research_work_use_id,
    u.research_work_id::text     as research_work_id,
    u.use_kind::text             as use_kind,
    u.how_we_use::text           as how_we_use,
    u.used_on_path::text         as used_on_path
from {{ ref('research_work_use_seed') }} as u
