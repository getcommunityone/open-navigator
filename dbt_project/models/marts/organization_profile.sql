{{ config(
    materialized='table',
    tags=['marts', 'organization', 'serving'],
    indexes=[
      {'columns': ['master_org_id'], 'unique': true}
    ]
) }}

/*
    Identity of the organizations the site links to from company_grant (#1076).
    Grain: one row per master_org_id.

    mdm_organization is about 1.7 GB and is not copied to Neon, so a grantee that
    exists only there 404s on the hosted organization page and Funded by cannot
    open it. This table keeps the columns GET /api/organizations/{id} reads, and
    only the organizations company_grant links: the company, its foundation, and
    the grantee when the grant mart resolved one. Dollar figures stay on
    company_grant. A master_org_id that is not in mdm_organization is left out.

    PK master_org_id. FK master_org_id -> mdm_organization.
    first_seen_year and last_seen_year are integer calendar years.
*/

with linked as (
    select master_org_id
    from {{ ref('company_grant') }}
    where master_org_id is not null
    union
    select foundation_master_org_id
    from {{ ref('company_grant') }}
    where foundation_master_org_id is not null
    union
    select grantee_master_org_id
    from {{ ref('company_grant') }}
    where grantee_master_org_id is not null
)

select
    o.master_org_id::text                                           as master_org_id,
    o.org_name::text                                                as org_name,
    o.org_type::text                                                as org_type,
    o.org_subtype::text                                             as org_subtype,
    o.ein::text                                                     as ein,
    o.city_norm::text                                               as city_norm,
    o.state_code::text                                              as state_code,
    o.website::text                                                 as website,
    o.first_seen_year::integer                                      as first_seen_year,
    o.last_seen_year::integer                                       as last_seen_year,
    o.name_history::jsonb                                           as name_history
from linked as l
inner join {{ ref('mdm_organization') }} as o
    on o.master_org_id = l.master_org_id
