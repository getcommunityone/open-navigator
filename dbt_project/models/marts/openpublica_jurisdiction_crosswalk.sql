/*
    gold.openpublica_jurisdiction_crosswalk — which of our jurisdictions each Open Publica government is (#2190).

    GRAIN: one row per Open Publica government_id (all of them; jurisdiction_id null when no match).

    Match, within the same state (Open Publica's lowercase state name -> jurisdictions.state_code):
      0. override         — reviewed mapping in seed openpublica_government_override (#2198, consolidated
                            city-counties and alternate official names);
      1. exact_name       — the place part of "<place>, <State>" equals jurisdictions.name (case, punctuation,
                            hyphens and spacing ignored);
      2. suffix_stripped  — equal after dropping a trailing city/town/village/borough/township word on both sides.
    Ties prefer the type the name implies (a name ending "County"/"Parish" -> county, "Township" -> town;
    otherwise city, then town),
    then the one nearest Open Publica's point, then the larger population. School districts and states are never
    candidates.

    PK : government_id
    FK : jurisdiction_id -> jurisdictions (nullable)
*/

with

gov as (
    select * from {{ ref('stg_openpublica__governments') }}
),

states as (
    select distinct on (lower(state_name))
        lower(state_name) as state_name_lower, state_code, state_name
    from {{ ref('jurisdictions') }}
    where state_name is not null and state_code is not null
    order by lower(state_name), state_code
),

j as (
    select
        jurisdiction_id,
        state_code,
        jurisdiction_type,
        population,
        latitude,
        longitude,
        trim(regexp_replace(regexp_replace(translate(lower(name), '-', ' '), '[^a-z0-9 ]', '', 'g'), '\s+', ' ', 'g'))
            as jname
    from {{ ref('jurisdictions') }}
    where jurisdiction_type in ('city', 'town', 'county')
),

cand as (
    select
        g.government_id,
        j.jurisdiction_id,
        case when j.jname = g.base_name then 1 else 2 end as name_rank,
        case
            when g.base_name ~ ' (county|parish)$' and j.jurisdiction_type = 'county' then 0
            when g.base_name ~ ' township$' and j.jurisdiction_type = 'town' then 0
            when g.base_name ~ ' township$' then 1
            when g.base_name !~ ' (county|parish)$' and j.jurisdiction_type = 'city' then 0
            when g.base_name !~ ' (county|parish)$' and j.jurisdiction_type = 'town' then 1
            else 2
        end as type_rank,
        j.population,
        -- squared degrees, longitude scaled by latitude: only used to rank candidates by nearness
        case when g.latitude is not null and j.latitude is not null then
            power(j.latitude - g.latitude, 2)
            + power((j.longitude - g.longitude) * cos(radians(g.latitude)), 2)
        end as dist2
    from gov as g
    join states as s on s.state_name_lower = g.state_name_lower
    join j on j.state_code = s.state_code
        and (
            j.jname = g.base_name
            or regexp_replace(j.jname, ' (city|town|village|borough|township)$', '')
             = regexp_replace(g.base_name, ' (city|town|village|borough|township)$', '')
        )
),

best as (
    select distinct on (government_id)
        government_id, jurisdiction_id, name_rank
    from cand
    order by government_id, name_rank, type_rank, dist2 nulls last, population desc nulls last, jurisdiction_id
),

overrides as (
    select government_id, jurisdiction_id
    from {{ ref('openpublica_government_override') }}
)

select
    g.government_id::text                                                       as government_id,
    g.government_name::text                                                     as government_name,
    coalesce(o.jurisdiction_id, b.jurisdiction_id)::text                        as jurisdiction_id,
    (case
        when o.jurisdiction_id is not null then 'override'
        when b.name_rank = 1 then 'exact_name'
        when b.name_rank = 2 then 'suffix_stripped'
    end)::text                                                                  as match_method,
    s.state_code::text                                                          as state_code,
    s.state_name::text                                                          as state_name
from gov as g
left join states as s on s.state_name_lower = g.state_name_lower
left join overrides as o on o.government_id = g.government_id
left join best as b on b.government_id = g.government_id
