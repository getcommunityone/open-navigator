{{ config(materialized='table', tags=['jurisdictions', 'websites', 'coverage']) }}

/*
jurisdiction_website_coverage (#2738): how many governments have a website, by state and by the class the state itself
uses (city, town, village, borough, township, plantation, parish, CDP …), with active governments kept apart from
statistical and nonfunctioning places.

Our own split (city / town / county in `jurisdictions`) hides the real gaps: "city" includes census-designated places
(LSAD 57), which have no government and so no website, and "town" is every county subdivision, of which fewer than half
are active governments. Owner, 2026-12-09: our classes may not match each state's.

GRAIN: one row per (state_code, jurisdiction_type, legal_class, funcstat).
  - legal_class: places from the Census LSAD code; county subdivisions from the legal descriptor the Census puts at the
    end of the name ("Brown township", "Oakland town", "Lincoln plantation"), which int_jurisdictions strips, so it is
    read from the bronze gazetteer row by geoid; counties from their name ("Parish", "Borough", "Census Area").
  - funcstat: Census functional status. A = active government. S = statistical (CDPs, CCDs), N = nonfunctioning,
    F = fictitious, I = inactive; B, C, G = active with a special status. is_active_government is A, B, C or G.
WEBSITE: jurisdictions.website_url, non-empty.
*/

with

base as (
    select
        i.jurisdiction_id,
        i.state_code,
        i.jurisdiction_type,
        i.geoid,
        nullif(i.lsad, '') as lsad,
        coalesce(nullif(i.funcstat, ''), '?') as funcstat,
        i.name,
        i.state
    from {{ ref('int_jurisdictions') }} i
    where i.jurisdiction_type in ('municipality', 'township', 'county')
),

township_label as (
    select
        t.geoid,
        lower(substring(t.name from '\s((?:[a-z][a-z]*\s)*[a-z][a-z]*|CCD|UT)$')) as label
    from {{ source('bronze', 'bronze_jurisdictions_townships') }} t
),

classed as (
    select
        b.*,
        case
            when b.jurisdiction_type = 'municipality' then
                case b.lsad
                    when '25' then 'city'
                    when '43' then 'town'
                    when '47' then 'village'
                    when '21' then 'borough'
                    when '57' then 'CDP'
                    when '53' then 'city and borough'
                    when '37' then 'municipality'
                    when '35' then 'municipality'
                    when '55' then 'comunidad'
                    when '62' then 'zona urbana'
                    when 'CG' then 'consolidated government'
                    when 'UG' then 'unified government'
                    when 'MG' then 'metropolitan government'
                    when 'UC' then 'urban county'
                    when 'CN' then 'corporation'
                    else coalesce('LSAD ' || b.lsad, 'unknown')
                end
            when b.jurisdiction_type = 'township' then coalesce(tl.label, 'unknown')
            else
                case
                    when b.name ~* '\mparish$' then 'parish'
                    when b.name ~* '\mcity and borough$' then 'city and borough'
                    when b.name ~* '\mborough$' then 'borough'
                    when b.name ~* '\mcensus area$' then 'census area'
                    when b.name ~* '\mmunicipality$' then 'municipality'
                    when b.name ~* '\mcity$' then 'independent city'
                    else 'county'
                end
        end as legal_class
    from base b
    left join township_label tl
        on b.jurisdiction_type = 'township' and tl.geoid = b.geoid
)

select
    c.state_code::text                                                  as state_code,
    max(c.state)::text                                                  as state,
    case c.jurisdiction_type when 'municipality' then 'city' when 'township' then 'town' else c.jurisdiction_type end::text
                                                                        as jurisdiction_type,
    c.legal_class::text                                                 as legal_class,
    c.funcstat::text                                                    as funcstat,
    (c.funcstat in ('A', 'B', 'C', 'G'))                                as is_active_government,
    count(*)::integer                                                   as n_jurisdictions,
    count(*) filter (where nullif(trim(j.website_url), '') is not null)::integer
                                                                        as n_with_website,
    round(100.0 * count(*) filter (where nullif(trim(j.website_url), '') is not null) / count(*), 1)
                                                                        as pct_with_website
from classed c
left join {{ ref('jurisdictions') }} j on j.jurisdiction_id = c.jurisdiction_id
where c.state_code is not null
group by c.state_code, c.jurisdiction_type, c.legal_class, c.funcstat
