{{ config(materialized='table', tags=['research', 'serving']) }}

/*
    One row per author or founder of a served research work (#4762), by published name only. orcid stays null until
    the author verifies their profile. Decision record: web_docs/docs/development/research-and-partners.md.
*/

select
    a.research_author_id::text as research_author_id,
    a.display_name::text       as display_name,
    a.orcid::text              as orcid
from {{ ref('research_author_seed') }} as a
where exists (
    select 1
    from {{ ref('research_work_author_seed') }} as wa
    join {{ ref('research_work') }} as w on w.research_work_id = wa.research_work_id
    where wa.research_author_id = a.research_author_id
)
