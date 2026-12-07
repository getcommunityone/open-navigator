/*
    How to use a common public service where a person lives (#2357, #2294 get_service).
    Grain: one row per (jurisdiction_id, service).
    Source: the public_service_link_curated seed, read by hand from official sites.
    A state service (boat registration: no jurisdiction_id in the seed) is carried on every city, town and county of
    that state, scope 'state'. A place's own row (scope 'local') wins over the state's for the same service.
*/

with curated as (
    select
        nullif(btrim(state_code), '')       as state_code,
        nullif(btrim(jurisdiction_id), '')  as jurisdiction_id,
        btrim(service)                      as service,
        nullif(btrim(service_name), '')     as service_name,
        nullif(btrim(portal_url), '')       as portal_url,
        btrim(source_url)                   as source_url,
        case when nullif(btrim(steps), '') is not null then string_to_array(btrim(steps), ' | ') end         as steps,
        case when nullif(btrim(documents), '') is not null then string_to_array(btrim(documents), ' | ') end as documents,
        nullif(btrim(fees_text), '')        as fees_text,
        nullif(btrim(phone), '')            as phone,
        checked_date::date                  as checked_date,
        nullif(btrim(notes), '')            as notes
    from {{ ref('public_service_link_curated') }}
),

local_rows as (
    select c.*, 'local'::text as scope
    from curated as c
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = c.jurisdiction_id
),

state_rows as (
    select
        c.state_code, j.jurisdiction_id, c.service, c.service_name, c.portal_url, c.source_url, c.steps,
        c.documents, c.fees_text, c.phone, c.checked_date, c.notes, 'state'::text as scope
    from curated as c
    inner join {{ ref('jurisdictions') }} as j
        on j.state_code = c.state_code and j.jurisdiction_type in ('city', 'town', 'county')
    where c.jurisdiction_id is null
),

picked as (
    select distinct on (jurisdiction_id, service) *
    from (select * from local_rows union all select * from state_rows) as u
    order by jurisdiction_id, service, (scope = 'local') desc
)

select
    md5(p.jurisdiction_id || '|' || p.service)::text   as public_service_link_id,
    p.jurisdiction_id::text                            as jurisdiction_id,
    p.service::text                                    as service,
    p.service_name::text                               as service_name,
    p.scope::text                                      as scope,
    p.portal_url::text                                 as portal_url,
    p.steps::text[]                                    as steps,
    p.documents::text[]                                as documents,
    p.fees_text::text                                  as fees_text,
    p.phone::text                                      as phone,
    p.source_url::text                                 as source_url,
    p.checked_date::date                               as checked_date,
    p.notes::text                                      as notes,
    p.state_code::text                                 as state_code,
    {{ state_code_to_name('p.state_code') }}::text     as state
from picked as p
