{{ config(
    materialized='table',
    tags=['gold', 'homelessness'],
    indexes=[{'columns': ['state_code']}],
) }}

/*
    Continuums of Care: the local planning bodies for homelessness help, with HUD's referral contact (#2355).
    Grain: one row per coc_code. PK: coc_code.

    Areas and names come from HUD's current grantee-area layer. The contact comes from an older HUD layer, so contact_year
    must be shown with it. A CoC with no contact on HUD's list has nulls: nothing is filled in.
*/

select
    a.coc_code,
    a.coc_name,
    a.state_code::varchar as state_code,
    s.state_name::text    as state,
    c.contact_title,
    c.contact_phone,
    c.contact_phone_ext,
    c.contact_email,
    case when c.contact_phone is not null or c.contact_email is not null then c.contact_year end as contact_year,
    a.area_updated_on,
    a.source_url          as area_source_url,
    case when c.contact_phone is not null or c.contact_email is not null then c.source_url end as contact_source_url
from {{ ref('stg_hud__continuum_of_care_area') }} as a
left join {{ ref('stg_hud__continuum_of_care_contact') }} as c on c.coc_code = a.coc_code
left join (
    select distinct on (state_code) state_code, name as state_name
    from {{ ref('stg_census_boundary') }}
    where layer = 'state'
    order by state_code, geoid
) as s on s.state_code = a.state_code
