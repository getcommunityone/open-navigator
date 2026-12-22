{{ config(materialized='table', tags=['marts', 'alpr_local_group']) }}

/*
    alpr_local_group (#2235): local groups organizing against Flock cameras, as listed by DeFlock at
    https://deflock.org/groups. One row per group (PK group_id = md5('deflock|' || lower(name) || '|' || state || '|' || coalesce(link_url, ''))).
    The groups are independently run and are not affiliated with DeFlock; every row credits DeFlock.

    state_code: the 2-letter code when the heading is a US state name (matched to the state names in OUR
    jurisdictions mart); null outside the US. state keeps the heading as shown ("Alabama", "Canada - Ontario").

    jurisdiction_id (nullable): area + state_code matched to OUR jurisdictions mart. A city or town named exactly
    as the area first (the most populous when several share a name); else a county when the area says
    "County"/"Co"; for a bare name that could be a county or a city met only once a Census suffix ("city", "town")
    is dropped, the one with more people. An area naming several places ("Chandler, Tempe, and
    Mesa") stays null: it is not one place.

    description (#2237): the group's own website's description (stg_deflock__group_site), null when its site wasn't
    read or says nothing; nothing is made up.
*/

with grp as (
    select * from {{ ref('stg_deflock__group') }}
),

site as (
    select group_key, description from {{ ref('stg_deflock__group_site') }}
),

us_states as (
    -- one state row per name (the lowest id if a state ever had two), for state_code and the state FK
    select state_key, state_code, jurisdiction_id
    from (
        select
            lower(state_name) as state_key,
            state_code,
            jurisdiction_id,
            row_number() over (partition by lower(state_name) order by jurisdiction_id) as rn
        from {{ ref('jurisdictions') }}
        where jurisdiction_type = 'state'
          and state_name is not null
    ) st
    where rn = 1
),

g as (
    select
        grp.*,
        s.state_code,
        s.jurisdiction_id as state_jurisdiction_id,
        site.description  as site_description,
        -- one place only: no list separators
        case when grp.area is not null and grp.area !~* '(,|;|/| and | & )' then grp.area end as one_area
    from grp
    left join us_states s
        on grp.country = 'US'
       and s.state_key = lower(grp.state)
    left join site
        on site.group_key = grp.group_key
),

keyed as (
    select
        g.*,
        regexp_replace(lower(trim(g.one_area)), '\s+(county|co\.?|parish)$', '') as county_key,
        g.one_area ~* '\s(county|co\.?|parish)$'                                  as says_county
    from g
),

city as (
    select
        jurisdiction_id,
        state_code,
        population,
        lower(trim(name)) as name_key,
        {{ conference_city_key('name') }} as city_key,
        row_number() over (
            partition by state_code, {{ conference_city_key('name') }}
            order by population desc nulls last, jurisdiction_id
        ) as rn
    from {{ ref('jurisdictions') }}
    where jurisdiction_type in ('city', 'town')
),

county as (
    select
        jurisdiction_id,
        state_code,
        population,
        regexp_replace(lower(trim(name)), '\s+(county|parish)$', '') as county_key,
        row_number() over (
            partition by state_code, regexp_replace(lower(trim(name)), '\s+(county|parish)$', '')
            order by population desc nulls last, jurisdiction_id
        ) as rn
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'county'
)

select
    md5('deflock|' || lower(k.name) || '|' || k.state || '|' || coalesce(k.link_url, ''))::text as group_id,
    k.name::text                                               as name,
    k.area::text                                               as area,
    k.state_code::text                                         as state_code,
    k.state::text                                              as state,
    k.country::text                                            as country,
    k.link_url::text                                           as website_url,
    k.link_kind::text                                          as link_kind,
    k.site_description::text                                   as description,
    -- A city named exactly as the area first. Otherwise, when the area could be a city met only once a Census suffix
    -- was dropped or a county of that name, the place with more people: "Polk" (Florida) is Polk County, not the town
    -- of Polk City; "Boise" is Boise City, not Boise County. An area that says "County" never takes a city.
    case
        when not k.says_county and ci.name_key = lower(trim(k.one_area)) then ci.jurisdiction_id
        when not k.says_county and ci.jurisdiction_id is not null and co.jurisdiction_id is not null
            then case when coalesce(ci.population, 0) > coalesce(co.population, 0)
                      then ci.jurisdiction_id else co.jurisdiction_id end
        else coalesce(co.jurisdiction_id, case when not k.says_county then ci.jurisdiction_id end)
    end::text                                                    as jurisdiction_id,
    k.state_jurisdiction_id::text                              as state_jurisdiction_id,
    k.source_url::text                                         as source_url,
    'DeFlock'::text                                            as source_name,
    k.fetched_at::timestamptz                                  as fetched_at
from keyed k
left join city ci
    on ci.rn = 1
   and ci.state_code = k.state_code
   and ci.city_key = {{ conference_city_key('k.one_area') }}
left join county co
    on co.rn = 1
   and co.state_code = k.state_code
   and co.county_key = k.county_key
