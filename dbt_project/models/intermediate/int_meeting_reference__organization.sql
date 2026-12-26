{{ config(
    materialized='table',
    tags=['intermediate', 'organization', 'openpublica'],
    contract={'enforced': true}
) }}

/*
    #4321: the organizations each Open Publica meeting talks about, with the one master organization each names.
    PRIVATE to the warehouse: nothing serves it yet.

    GRAIN: one row per (meeting_id, reference_norm).

    The match is deterministic, never fuzzy. normalize_org_name(name) equals mdm_organization.org_name_norm, the kinds
    agree, and exactly one organization fits, tried in this order:
      name_city      the same state and city as the meeting's place
      name_state     the same state
      name_national  a master organization with no state (a national company or federal body)
    A name that fits two organizations at the first step where it fits any is left unmatched, not guessed. One-word
    names match only nationally: "Hope" is some nonprofit in every state.
*/

with

reference as (
    select
        substring(r.meeting_key from '^openpublica:(.+)$')          as meeting_id,
        r.reference_norm,
        r.name,
        r.heard_name,
        r.type_code,
        r.meeting_role,
        r.quote,
        r.start_seconds,
        r.reference_source,
        r.confidence,
        {{ normalize_org_name('r.name') }}                          as name_norm
    from {{ source('bronze', 'bronze_meeting_reference') }} as r
    where r.is_current
      and r.reference_kind = 'organization'
      and r.meeting_key like 'openpublica:%'
),

placed as (
    select
        r.*,
        m.state_code,
        lower(trim(unaccent(regexp_replace(
            m.jurisdiction_name, '^(city|town|village|borough|township) of | (city|town|village|borough|township)$', '', 'gi'
        ))))                                                        as city_norm
    from reference as r
    inner join {{ ref('meeting_openpublica') }} as m on m.meeting_id = r.meeting_id
),

-- Each distinct name is looked up once.
wanted as (
    select distinct name_norm, type_code, state_code, city_norm
    from placed
    where name_norm is not null
),

candidate as (
    select
        w.name_norm,
        w.type_code,
        w.state_code,
        w.city_norm,
        o.master_org_id,
        case
            when o.state_code is null then 3
            when o.city_norm = w.city_norm then 1
            else 2
        end                                                         as step
    from wanted as w
    inner join {{ ref('mdm_organization') }} as o
        on o.org_name_norm = w.name_norm
       and (o.state_code is null or (o.state_code = w.state_code and w.name_norm like '% %'))
       and o.org_type = any(
            case w.type_code
                when 'company' then array['business', 'company', 'healthcare', 'other']
                when 'government' then array['government', 'other']
                when 'school' then array['education', 'nonprofit', 'government', 'other']
                when 'worship' then array['church']
                when 'nonprofit' then array['nonprofit', 'healthcare', 'education', 'other']
                else array['nonprofit', 'political', 'other']
            end
       )
),

matched as (
    select distinct on (name_norm, type_code, state_code, city_norm)
        name_norm,
        type_code,
        state_code,
        city_norm,
        step,
        min(master_org_id)                                          as master_org_id,
        count(*)                                                    as n_organizations
    from candidate
    group by name_norm, type_code, state_code, city_norm, step
    order by name_norm, type_code, state_code, city_norm, step
)

select
    p.meeting_id::text                                              as meeting_id,
    p.reference_norm::text                                          as reference_norm,
    p.name::text                                                    as organization_name,
    p.heard_name::text                                              as heard_name,
    p.type_code::text                                               as type_code,
    p.meeting_role::text                                            as meeting_role,
    p.quote::text                                                   as quote_text,
    p.start_seconds::integer                                        as start_seconds,
    p.reference_source::text                                        as reference_source,
    p.confidence::text                                              as confidence,
    m.master_org_id::text                                           as master_org_id,
    case when m.master_org_id is not null
        then (array['name_city', 'name_state', 'name_national'])[m.step]
    end::text                                                       as match_method
from placed as p
left join matched as m
    on m.name_norm = p.name_norm
   and m.type_code = p.type_code
   and m.state_code = p.state_code
   and m.city_norm = p.city_norm
   and m.n_organizations = 1
