/*
    How to use a common public service where a person lives (#2357, #2294 get_service; six more services, #5588).
    Grain: one row per (jurisdiction_id, service).
    Sources, in this order for the same place and service:
      1. the public_service_link_curated seed, read by hand from official sites: the place's own row (scope 'local'),
         then the state's. A state service (boat registration: no jurisdiction_id in the seed) is carried on every city,
         town and county of that state, scope 'state'.
      2. int_public_service_link__found: a link our survey found on the government's own page. It gives the link, its
         label, the page it was on and the day we read it, and no steps, documents, fees or phone.
    A hand-checked row always wins over a found one.
*/

-- The services whose found links are served. A service is added only after a hand check of 100 of its found links, picked
-- at random, with at least 95% right (web_docs/docs/data-sources/public-services.md has each result).
{% set found_services_checked = ['local_code'] %}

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

found_rows as (
    select
        state_code, jurisdiction_id, service, service_name, portal_url, source_url, null::text[] as steps,
        null::text[] as documents, null::text as fees_text, null::text as phone, checked_date, null::text as notes,
        'local'::text as scope
    from {{ ref('int_public_service_link__found') }}
    where service in ('{{ found_services_checked | join("', '") }}')
),

picked as (
    select distinct on (jurisdiction_id, service) *
    from (
        select 1 as preference, * from local_rows
        union all
        select 2 as preference, * from state_rows
        union all
        select 3 as preference, * from found_rows
    ) as u
    order by jurisdiction_id, service, preference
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
