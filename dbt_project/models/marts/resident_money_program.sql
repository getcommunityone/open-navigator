/*
    Resident-facing money programs, incentives, deductions, short-term rental licenses/fees, and boat/gun licenses.
    Grain: one row per (jurisdiction_id, program_key).
    Source: resident_money_program_curated seed, read from official government sites.
    A state row (no jurisdiction_id in the seed) is carried on every city, town and county of that state, scope 'state'.
    A place's own row (scope 'local') wins over the state's for the same program_key.
    sections is a text[] containing 'money' and/or 'entertainment' so boat and gun licenses surface in both sections.
*/

with curated as (
    select
        nullif(btrim(state_code), '')       as state_code,
        nullif(btrim(jurisdiction_id), '')  as jurisdiction_id,
        btrim(program_key)                  as program_key,
        btrim(program_name)                 as program_name,
        btrim(category)                     as category,
        string_to_array(btrim(sections), '|') as sections,
        nullif(btrim(summary), '')          as summary,
        nullif(btrim(eligibility), '')      as eligibility,
        nullif(btrim(fees_text), '')        as fees_text,
        case when nullif(btrim(steps), '') is not null then string_to_array(btrim(steps), ' | ') end         as steps,
        case when nullif(btrim(documents), '') is not null then string_to_array(btrim(documents), ' | ') end as documents,
        nullif(btrim(portal_url), '')       as portal_url,
        btrim(source_url)                   as source_url,
        nullif(btrim(phone), '')            as phone,
        checked_date::date                  as checked_date,
        nullif(btrim(notes), '')            as notes
    from {{ ref('resident_money_program_curated') }}
),

local_rows as (
    select c.*, 'local'::text as scope
    from curated as c
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = c.jurisdiction_id
),

state_rows as (
    select
        c.state_code, j.jurisdiction_id, c.program_key, c.program_name, c.category, c.sections,
        c.summary, c.eligibility, c.fees_text, c.steps, c.documents, c.portal_url, c.source_url,
        c.phone, c.checked_date, c.notes, 'state'::text as scope
    from curated as c
    inner join {{ ref('jurisdictions') }} as j
        on j.state_code = c.state_code and j.jurisdiction_type in ('city', 'town', 'county')
    where c.jurisdiction_id is null
),

picked as (
    select distinct on (jurisdiction_id, program_key) *
    from (select * from local_rows union all select * from state_rows) as u
    order by jurisdiction_id, program_key, (scope = 'local') desc
)

select
    md5(p.jurisdiction_id || '|' || p.program_key)::text as resident_money_program_id,
    p.jurisdiction_id::text                              as jurisdiction_id,
    p.program_key::text                                  as program_key,
    p.program_name::text                                 as program_name,
    p.category::text                                     as category,
    p.sections::text[]                                   as sections,
    p.scope::text                                        as scope,
    p.summary::text                                      as summary,
    p.eligibility::text                                  as eligibility,
    p.fees_text::text                                    as fees_text,
    p.steps::text[]                                      as steps,
    p.documents::text[]                                  as documents,
    p.portal_url::text                                   as portal_url,
    p.source_url::text                                   as source_url,
    p.phone::text                                        as phone,
    p.checked_date::date                                 as checked_date,
    p.notes::text                                        as notes,
    p.state_code::text                                   as state_code,
    {{ state_code_to_name('p.state_code') }}::text       as state
from picked as p
