{#- Indexes use dbt's indexes config (named per build). A fixed-name "create index if not exists" post_hook is skipped on rebuild while the old table holds the name, and the index is lost with it (#2900). -#}
{{ config(
    materialized='table',
    indexes=[
        {'columns': ['state_code']},
        {'columns': ['jurisdiction_id']},
        {'columns': ['service_tags'], 'type': 'gin'},
    ],
) }}
/*
    Homeless shelters, food pantries, women's shelters, transitional housing and health care
    sites, with service tags (#2285).
    Grain: one row per resource site per source (resource_id = 'hsd:<listing_id>', 'hrsa:<site_key>',
    'feedam:<service_id>' or 'gov:<layer_id>:<feature_id>').

    Sources:
      hsd  : HomelessShelterDirectory.org listings (stg_shelter_directory__listing).
      hrsa : HRSA health center service sites, FQHCs and look-alikes (stg_hrsa__health_center_site).
      feedam : Feed America's open HSDS food directory, CC BY 4.0 (stg_hsds__service_location, #2309):
             food pantries, food banks, soup kitchens, fridges, emergency food, delivered meals,
             and SNAP/WIC/state benefit offices (tag benefits_help). School and summer meal
             sites and FQHCs are left out. Its catch-all 'food-pantries' category also holds hospices, dialysis
             centers, apartment blocks and supermarkets, so a listing in that category alone is kept only with a page
             of its own or a name that says food (macro name_says_food, #4281). Bronze keeps every listing.
      ws   : WomenShelters.org listings (stg_womenshelters__listing, #2288): no street, no coordinates;
             placed by city name. Every row counts as a shelter that serves women.
      gov  : government open-data shelter layers, a city, county or state agency's own ArcGIS layer
             (stg_shelter_open_data__feature, layers in the shelter_open_data_layer seed, #2310).
             Every row counts as a shelter. A layer marked withhold_location (domestic violence)
             has its locations withheld. Rows with no name are left out.

    Tags come from the source's own service flags where it has them, else from the listing's
    own words (case-insensitive phrase match on name and description):
      is_shelter              every gov row; hsd listed as a shelter, its emergency/day/men's/women's/family/DV flags, or "shelter" in the name
      is_food_pantry          hsd food bank/soup kitchen/bag lunch flags or type foodbank, or "food pantry/bank", "soup kitchen"
      serves_women            hsd women's flag, or "women"/"woman" in the name
      allows_pets             listing text says pets are allowed/welcome/accepted or pet-friendly, or offers pet
                              shelter/kennels; a "no pets" sentence turns it off. No source has a pets flag.
      has_health_care         every hrsa site; hsd medical flag
      is_transitional_housing hsd transitional flag, or "transitional housing/living/program" in the text
    A tag that isn't shown is false, never guessed.

    Placement: point-in-polygon on Census 1:500k boundaries (as alpr_camera). A row without
    coordinates is placed in the city of its name in its state when exactly one city has that
    name (placed_by = 'city_name'). A Feed America point shared with another street number is the middle of the ZIP code
    (#4281): it places the row in its city and county (placed_by = 'zip_center') but is never served as its coordinates, so
    nothing gives a distance to it. A Census-geocoded point for the address is used in its place. jurisdiction_id is
    the city when the point is in one, else the county; null when the source gave no coordinates.

    Domestic violence shelters keep their location confidential for residents' safety. For a
    row flagged domestic violence by the source, or matching private-shelter terms in its
    name or description (domestic violence/abuse, intimate partner violence, partner abuse,
    family violence, battered women/spouse/person, sexual assault, rape crisis, safe house,
    DV/abuse shelter, violence crisis/prevention/intervention/shelter/center/services,
    women's crisis/safe), the street address, latitude and longitude are null
    (location_withheld = true). Any other listing sharing the same normalized name, city
    and state_code also has its location withheld (#5272). The city, ZIP, county and
    jurisdiction are kept so the place can still be listed by area, with its phone number.

    Faith-based providers (#2319, #3712): is_faith_based, faith_affiliation and faith_basis come from
    macro faith_based_flag in precedence order:
      1. source_category         : source directory category/taxonomy marks the listing faith-based
      2. irs_church_or_religious : matched in bronze_organizations_nonprofits_irs with foundation = '10'
                                   (church) or NTEE major group X (religion-related), on state + exact
                                   case-insensitive name + (city or 5-digit ZIP)
      3. name_match              : faith_based_org_rule seed matches the cleaned organization name
    is_faith_based is true or null, never false: an unmatched row is unknown. faith_affiliation is kept
    whenever a network rule matches, regardless of which basis won. The flag describes the organization
    only, and nothing is ranked by it.

    where_inside (#2581): the suite, floor or building the source wrote into the address
    (macro address_where_inside); null when it names none, and for withheld locations.
*/

with hsd as (
    select
        'hsd:' || listing_id::text                         as resource_id,
        'homelessshelterdirectory'                         as source,
        listing_id::text                                   as source_record_id,
        name,
        coalesce(listing_type, 'shelter')                  as resource_type,
        listing_type::text                                 as source_category,
        description_text                                   as description,
        address, city, state_code, zip, phone, website_url, latitude, longitude,
        flag_men, flag_women, flag_family, flag_youth, flag_veterans, flag_domestic_violence,
        flag_transitional, flag_emergency, flag_day_shelter, flag_food_bank, flag_soup_kitchen,
        flag_bag_lunch, flag_medical, flag_mental_health, flag_substance_use, flag_legal_aid,
        source_url,
        'HomelessShelterDirectory.org'                     as attribution,
        array[]::text[]                                    as extra_tags,
        coalesce(source_updated_at::timestamptz, last_seen_at) as last_updated_at,
        last_seen_at
    from {{ ref('stg_shelter_directory__listing') }}
),

hrsa as (
    select
        'hrsa:' || site_key                                as resource_id,
        'hrsa'                                             as source,
        site_key                                           as source_record_id,
        name,
        'health_center'                                    as resource_type,
        location_setting::text                             as source_category,
        concat_ws(' · ', health_center_type, health_center_name, location_setting) as description,
        address, city, state_code, zip, phone, website_url, latitude, longitude,
        false as flag_men, false as flag_women, false as flag_family, false as flag_youth,
        false as flag_veterans, false as flag_domestic_violence, false as flag_transitional,
        false as flag_emergency, false as flag_day_shelter, false as flag_food_bank,
        false as flag_soup_kitchen, false as flag_bag_lunch, true as flag_medical,
        false as flag_mental_health, false as flag_substance_use, false as flag_legal_aid,
        source_url,
        'HRSA Data Warehouse (U.S. Health Resources and Services Administration)' as attribution,
        array[]::text[]                                    as extra_tags,
        last_seen_at                                       as last_updated_at,
        last_seen_at
    from {{ ref('stg_hrsa__health_center_site') }}
),

feedam as (
    select
        'feedam:' || service_id                            as resource_id,
        'feedam'                                           as source,
        service_id                                         as source_record_id,
        name,
        case
            when taxonomy_term_ids && array['food-pantries', 'mobile-food-pantries'] then 'food_pantry'
            when 'food-banks' = any(taxonomy_term_ids) then 'foodbank'
            when 'soup-kitchens' = any(taxonomy_term_ids) then 'soup_kitchen'
            when 'community-fridges' = any(taxonomy_term_ids) then 'community_fridge'
            when 'emergency-food' = any(taxonomy_term_ids) then 'emergency_food'
            when 'home-delivered-meals' = any(taxonomy_term_ids) then 'home_delivered_meals'
            when taxonomy_term_ids && array['wic-offices'] then 'wic_office'
            else 'benefits_office'
        end                                                as resource_type,
        array_to_string(taxonomy_term_ids, ' ')            as source_category,
        description,
        address, city, state_code, zip, phone, website_url,
        case when not is_shared_point then latitude end    as latitude,
        case when not is_shared_point then longitude end   as longitude,
        false as flag_men, false as flag_women, false as flag_family, false as flag_youth,
        false as flag_veterans, false as flag_domestic_violence, false as flag_transitional,
        false as flag_emergency, false as flag_day_shelter,
        (taxonomy_term_ids && array['food-pantries', 'mobile-food-pantries', 'food-banks',
            'community-fridges', 'emergency-food'])        as flag_food_bank,
        ('soup-kitchens' = any(taxonomy_term_ids))         as flag_soup_kitchen,
        false as flag_bag_lunch, false as flag_medical,
        false as flag_mental_health, false as flag_substance_use, false as flag_legal_aid,
        'https://feedam.org'                               as source_url,
        'Data from Feed America, feedam.org, EIN 92-1761881 (CC BY 4.0)' as attribution,
        array_remove(array[
            case when taxonomy_term_ids && array['snap-enrollment', 'snap-application-assistance',
                'state-assistance-offices', 'wic-offices'] then 'benefits_help' end,
            case when 'home-delivered-meals' = any(taxonomy_term_ids) then 'meals_delivered' end
        ], null)                                           as extra_tags,
        coalesce(source_updated_at::timestamptz, last_seen_at) as last_updated_at,
        last_seen_at
    from {{ ref('stg_hsds__service_location') }}
    where source = 'feedam'
      and name is not null
      -- In scope: food and benefits help. School and summer meal sites (mostly schools) and
      -- FQHCs (already loaded from HRSA) are left out.
      and taxonomy_term_ids && array['food-pantries', 'mobile-food-pantries', 'food-banks', 'soup-kitchens',
          'community-fridges', 'emergency-food', 'home-delivered-meals', 'snap-enrollment',
          'snap-application-assistance', 'state-assistance-offices', 'wic-offices']
      -- The catch-all category on its own is no evidence of food (#4281).
      and (
          website_url is not null
          or taxonomy_term_ids && array['mobile-food-pantries', 'food-banks', 'soup-kitchens', 'community-fridges',
              'emergency-food', 'home-delivered-meals', 'snap-enrollment', 'snap-application-assistance',
              'state-assistance-offices', 'wic-offices']
          or {{ name_says_food('name') }}
      )
),

gov as (
    select
        'gov:' || layer_id || ':' || feature_id            as resource_id,
        'gov_open_data'                                    as source,
        layer_id || ':' || feature_id                      as source_record_id,
        name,
        'shelter'                                          as resource_type,
        null::text                                         as source_category,
        description,
        address, city, state_code, zip, phone, website_url, latitude, longitude,
        false as flag_men, false as flag_women, false as flag_family, false as flag_youth,
        false as flag_veterans, withhold_location as flag_domestic_violence, false as flag_transitional,
        false as flag_emergency, false as flag_day_shelter, false as flag_food_bank,
        false as flag_soup_kitchen, false as flag_bag_lunch, false as flag_medical,
        false as flag_mental_health, false as flag_substance_use, false as flag_legal_aid,
        layer_url                                          as source_url,
        publisher || ' (open data)'                        as attribution,
        array[]::text[]                                    as extra_tags,
        last_seen_at                                       as last_updated_at,
        last_seen_at
    from {{ ref('stg_shelter_open_data__feature') }}
    where name is not null
),

womenshelters as (
    select
        'ws:' || listing_id::text                          as resource_id,
        'womenshelters'                                    as source,
        listing_id::text                                   as source_record_id,
        name,
        'shelter'                                          as resource_type,
        null::text                                         as source_category,
        description,
        null::text as address, city, state_code, zip, phone, website_url,
        null::double precision as latitude, null::double precision as longitude,
        false as flag_men, true as flag_women, false as flag_family, false as flag_youth,
        false as flag_veterans, false as flag_domestic_violence, false as flag_transitional,
        false as flag_emergency, false as flag_day_shelter, false as flag_food_bank,
        false as flag_soup_kitchen, false as flag_bag_lunch, false as flag_medical,
        false as flag_mental_health, false as flag_substance_use, false as flag_legal_aid,
        source_url,
        'WomenShelters.org'                                as attribution,
        array[]::text[]                                    as extra_tags,
        last_seen_at                                       as last_updated_at,
        last_seen_at
    from {{ ref('stg_womenshelters__listing') }}
    where name is not null
),

unioned as (
    select * from hsd
    union all
    select * from hrsa
    union all
    select * from feedam
    union all
    select * from gov
    union all
    select * from womenshelters
),

irs_religious as (
    select
        btrim(state_code)                       as state_code,
        lower(btrim(name))                      as name_lc,
        lower(btrim(coalesce(city, '')))        as city_lc,
        left(btrim(coalesce(zip_code, '')), 5)  as zip5
    from {{ source('bronze', 'bronze_organizations_nonprofits_irs') }}
    where state_code is not null
      and name is not null
      and (
          btrim(coalesce(foundation, '')) = '10'
          or upper(left(btrim(coalesce(ntee_cd, '')), 1)) = 'X'
      )
),

irs_religious_city as (
    select distinct state_code, name_lc, city_lc
    from irs_religious
    where city_lc <> ''
),

irs_religious_zip as (
    select distinct state_code, name_lc, zip5
    from irs_religious
    where zip5 <> ''
),

unioned_with_irs as (
    select
        u.*,
        (ic.name_lc is not null or iz.name_lc is not null) as irs_is_religious
    from unioned as u
    left join irs_religious_city as ic
        on ic.state_code = u.state_code
       and ic.name_lc = lower(btrim(u.name))
       and ic.city_lc = lower(btrim(coalesce(u.city, '')))
    left join irs_religious_zip as iz
        on iz.state_code = u.state_code
       and iz.name_lc = lower(btrim(u.name))
       and iz.zip5 = left(btrim(coalesce(u.zip, '')), 5)
),

faith as (
    {{ faith_based_flag(
        'unioned_with_irs',
        source_category_col='source_category',
        irs_religious_col='irs_is_religious'
    ) }}
),

worship as (
    {{ place_of_worship_flag('unioned') }}
),

tagged as (
    select
        u.*,
        coalesce(u.name, '') || ' ' || coalesce(u.description, '') as txt,
        -- #2678: a Census-geocoded point for a street address the source gave without coordinates.
        g.latitude  as geo_latitude,
        g.longitude as geo_longitude,
        -- #4281: the middle of the ZIP code, for placing the row in its city and county only.
        area.latitude  as area_latitude,
        area.longitude as area_longitude
    from unioned as u
    left join {{ source('bronze', 'bronze_homeless_resource_geocode') }} as g
        on g.resource_id = u.resource_id and g.match_status = 'match'
    left join {{ ref('stg_hsds__service_location') }} as area
        on u.source = 'feedam' and area.source = 'feedam' and area.is_shared_point
       and area.service_id = u.source_record_id
),

tags_raw as (
    select
        t.*,
        t.source in ('gov_open_data', 'womenshelters') or (t.source = 'homelessshelterdirectory' and (
            t.resource_type = 'shelter'
            or t.flag_emergency or t.flag_day_shelter or t.flag_men or t.flag_women or t.flag_family
            or t.flag_domestic_violence or t.name ~* '\mshelter'
        ))                                                                     as is_shelter,
        (t.resource_type = 'foodbank' or t.flag_food_bank or t.flag_soup_kitchen or t.flag_bag_lunch
            or t.txt ~* '\m(food pantry|food pantries|food bank|soup kitchen)')     as is_food_pantry,
        (t.flag_women or t.name ~* '\m(women|woman|women''s)\M')               as serves_women,
        (
            t.txt ~* '(\mpets? (are |is )?(welcome|allowed|accepted|permitted)|\mpet[- ]friendly|\m(accepts?|allows?|welcomes?) (your )?pets?\M|\mpets? (shelter|kennels?|boarding|foster)|\msafe haven for pets)'
            and not t.txt ~* '(\mno pets\M|\mpets? (are |is )?not (allowed|permitted|accepted)|\mdo(es)? not (accept|allow) pets)'
        )                                                                      as allows_pets,
        t.flag_medical                                                         as has_health_care,
        (t.flag_transitional or t.txt ~* '\mtransitional (housing|living|program|shelter)')   as is_transitional_housing,
        btrim(regexp_replace(lower(coalesce(t.name, '')), '[^a-z0-9]+', ' ', 'g')) as name_key,
        lower(btrim(coalesce(t.city, '')))                                     as city_key,
        (
            t.flag_domestic_violence
            or t.txt ~* '\m(domestic (violence|abuse)|intimate partner violence|partner abuse|family violence|battered (women|woman|spouse|spouses|person|persons)|sexual assault|rape crisis|safe ?houses?|dv shelters?|abuse shelters?|violence (crisis|prevention|intervention|shelters?|centers?|centres?|services)|women[''’]?s (crisis|safe))\M'
        )                                                                      as location_withheld_direct
    from tagged as t
),

-- #5272: withhold a private shelter's location across every listing sharing the same
-- normalized name, city and state_code — not only the single row flagged by its source.
withheld_keys as (
    select distinct state_code, city_key, name_key
    from tags_raw
    where location_withheld_direct
      and state_code is not null
      and city_key <> ''
      and name_key <> ''
),

tags as (
    select
        tr.*,
        (tr.location_withheld_direct or wk.name_key is not null)               as location_withheld
    from tags_raw as tr
    left join withheld_keys as wk
        on wk.state_code = tr.state_code
       and wk.city_key = tr.city_key
       and wk.name_key = tr.name_key
),

pt as materialized (
    select
        tg.*,
        case when tg.latitude is not null and tg.longitude is not null
            then ST_SetSRID(ST_MakePoint(tg.longitude, tg.latitude), 4326)
             when tg.geo_latitude is not null and tg.geo_longitude is not null and not tg.location_withheld
            then ST_SetSRID(ST_MakePoint(tg.geo_longitude, tg.geo_latitude), 4326)
             when tg.area_latitude is not null and tg.area_longitude is not null
            then ST_SetSRID(ST_MakePoint(tg.area_longitude, tg.area_latitude), 4326) end as geom_pt
    from tags as tg
),

in_county as (
    select distinct on (p.resource_id) p.resource_id, b.geoid, b.name_lsad
    from pt as p
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'county' and ST_Intersects(b.geom, p.geom_pt)
    where p.geom_pt is not null
    order by p.resource_id, b.geoid
),

in_place as (
    select distinct on (p.resource_id) p.resource_id, b.geoid, b.name
    from pt as p
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'place' and ST_Intersects(b.geom, p.geom_pt)
    where p.geom_pt is not null
    order by p.resource_id, b.geoid
),

county_j as (
    select geoid, jurisdiction_id from {{ ref('jurisdictions') }} where jurisdiction_type = 'county'
),

place_j as (
    select geoid, jurisdiction_id from {{ ref('jurisdictions') }} where jurisdiction_type = 'city'
),

-- For a row without coordinates: the city of that name in its state, when exactly one city has it.
city_name_j as (
    select lower(name) as city_lc, state_code, min(jurisdiction_id) as jurisdiction_id, min(geoid) as geoid, min(name) as name
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'city'
    group by 1, 2
    having count(*) = 1
)

select
    p.resource_id::text                                        as resource_id,
    p.source::text                                             as source,
    p.source_record_id::text                                   as source_record_id,
    p.name::text                                               as name,
    p.resource_type::text                                      as resource_type,
    p.description::text                                        as description,
    case when p.location_withheld then null else p.address end::text as address,
    case when p.location_withheld then null else {{ address_where_inside('p.address') }} end::text as where_inside,
    p.city::text                                               as city,
    p.state_code::text                                         as state_code,
    {{ state_code_to_name('p.state_code') }}::text             as state,
    p.zip::text                                                as zip,
    p.phone::text                                              as phone,
    p.website_url::text                                        as website_url,
    case when p.location_withheld then null
         when p.latitude is not null and p.longitude is not null then p.latitude else p.geo_latitude end::double precision  as latitude,
    case when p.location_withheld then null
         when p.latitude is not null and p.longitude is not null then p.longitude else p.geo_longitude end::double precision as longitude,
    p.location_withheld::boolean                               as location_withheld,
    p.is_shelter::boolean                                      as is_shelter,
    p.is_food_pantry::boolean                                  as is_food_pantry,
    p.serves_women::boolean                                    as serves_women,
    p.allows_pets::boolean                                     as allows_pets,
    p.has_health_care::boolean                                 as has_health_care,
    p.is_transitional_housing::boolean                         as is_transitional_housing,
    fb.is_faith_based::boolean                                 as is_faith_based,
    fb.faith_affiliation::text                                 as faith_affiliation,
    fb.faith_basis::text                                       as faith_basis,
    -- #4319: a health center site (HRSA) is run by the health center, whatever building or street it is named for.
    case when p.source <> 'hrsa' then pw.is_place_of_worship end::boolean as is_place_of_worship,
    array_remove(array[
        case when p.is_shelter then 'shelter' end,
        case when p.is_food_pantry then 'food_pantry' end,
        case when p.serves_women then 'women' end,
        case when p.allows_pets then 'pets_allowed' end,
        case when p.has_health_care then 'health_care' end,
        case when p.is_transitional_housing then 'transitional_housing' end,
        case when p.flag_men then 'men' end,
        case when p.flag_family then 'families' end,
        case when p.flag_youth then 'youth' end,
        case when p.flag_veterans then 'veterans' end,
        case when p.flag_domestic_violence or p.location_withheld then 'domestic_violence' end,
        case when p.flag_day_shelter then 'day_shelter' end,
        case when p.flag_soup_kitchen then 'soup_kitchen' end,
        case when p.flag_mental_health then 'mental_health' end,
        case when p.flag_substance_use then 'substance_use' end,
        case when p.flag_legal_aid then 'legal_aid' end
    ] || p.extra_tags, null)::text[]                                           as service_tags,
    co.geoid::text                                             as county_geoid,
    co.name_lsad::text                                         as county_name,
    cj.jurisdiction_id::text                                   as county_jurisdiction_id,
    coalesce(pl.geoid, cn.geoid)::text                         as place_geoid,
    coalesce(pl.name, cn.name)::text                           as place_name,
    coalesce(pj.jurisdiction_id, cn.jurisdiction_id)::text     as place_jurisdiction_id,
    coalesce(pj.jurisdiction_id, cj.jurisdiction_id, cn.jurisdiction_id)::text as jurisdiction_id,
    case when p.geom_pt is not null and p.latitude is null and p.area_latitude is not null
              and (p.geo_latitude is null or p.location_withheld) then 'zip_center'
         when p.geom_pt is not null then 'point'
         when cn.jurisdiction_id is not null then 'city_name' end::text as placed_by,
    p.source_url::text                                         as source_url,
    p.attribution::text                                        as attribution,
    p.last_updated_at::timestamptz                             as last_updated_at,
    p.last_seen_at::timestamptz                                as last_seen_at
from pt as p
left join faith as fb on fb.resource_id = p.resource_id
left join worship as pw on pw.resource_id = p.resource_id
left join in_county as co on co.resource_id = p.resource_id
left join county_j as cj on cj.geoid = co.geoid
left join in_place as pl on pl.resource_id = p.resource_id
left join place_j as pj on pj.geoid = pl.geoid
left join city_name_j as cn
    on p.geom_pt is null and cn.city_lc = lower(btrim(p.city)) and cn.state_code = p.state_code
