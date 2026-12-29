{{ config(materialized='table', tags=['research', 'serving']) }}

/* One row per author on a served research work, in the work's own order (#4762). */

select
    wa.research_work_id::text   as research_work_id,
    wa.research_author_id::text as research_author_id,
    wa.author_order::integer    as author_order,
    wa.author_role::text        as author_role
from {{ ref('research_work_author_seed') }} as wa
join {{ ref('research_work') }} as w on w.research_work_id = wa.research_work_id
