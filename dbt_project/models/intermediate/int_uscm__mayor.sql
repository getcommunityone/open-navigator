{{ config(materialized='view') }}

/*
    Mayors from the U.S. Conference of Mayors with the government they lead: its "Meet the Mayors" list (#5906) and the
    winners on its election results page (#5913).

    GRAIN: one row per jurisdiction_id. The rules that keep a wrong mayor off the site:

    - a mayor on the list whose next election date is not in the future is left out: the vote may have changed the mayor
      since the list was read. So is one with no date.
    - a winner counts for a year after the vote, and comes before the list. The page doesn't say when a winner takes
      office, so the title gives the month of the election and never says they are in office yet.
    - a name matches a place only when exactly one city or town in the state has it, and only one row of the source does.
      A city of 20,000 or more also matches when every other place of that name has under 5,000 people (#5943).
    - Washington DC and Honolulu are cities here although the Census Bureau doesn't count them as city governments.
*/

with place as (
    select
        jurisdiction_id,
        name,
        state_code,
        state_name,
        website_url,
        population,
        {{ city_match_key('name') }} as name_key,
        count(*) over (partition by state_code, {{ city_match_key('name') }}) as same_name_places,
        count(*) filter (where coalesce(population, 5000) >= 5000)
            over (partition by state_code, {{ city_match_key('name') }}) as same_name_large_places
    from {{ ref('jurisdictions') }}
    where (is_government and jurisdiction_type in ('city', 'town'))
       or (jurisdiction_type = 'city' and (state_code, name) in (('DC', 'Washington'), ('HI', 'Urban Honolulu')))
),

listed as (
    select
        *,
        {{ city_match_key('municipality_name') }} as name_key,
        count(*) over (partition by state_code, {{ city_match_key('municipality_name') }}) as same_name_rows
    from {{ ref('stg_uscm__mayor') }}
),

-- The newest election of each city, whether or not it has a winner yet.
election as (
    select distinct on (state_code, name_key)
        *
    from (
        select *, {{ city_match_key('municipality_name') }} as name_key
        from {{ ref('stg_uscm__mayor_election') }}
        where election_date <= current_date
    ) as held
    order by state_code, name_key, election_date desc, uscm_election_id
),

mayor as (
    select
        uscm_mayor_id, state_code, name_key, full_name, 'Mayor'::text as title,
        next_election_date, cast(null as date) as elected_on, source_url, read_at, 2 as preference
    from listed
    where same_name_rows = 1
      and next_election_date > current_date
    union all
    select
        uscm_election_id, state_code, name_key, winner_name,
        case when lower(winner_name) = lower(mayor_before) then 'Mayor'
             else 'Mayor, elected ' || to_char(election_date, 'FMMonth YYYY') end,
        cast(null as date), election_date, source_url, copied_at, 1
    from election
    where winner_name is not null
      and election_date > current_date - interval '1 year'
)

select distinct on (p.jurisdiction_id)
    m.uscm_mayor_id,
    p.jurisdiction_id,
    m.full_name,
    m.title,
    p.name                                          as jurisdiction_name,
    p.state_code,
    p.state_name                                    as state,
    p.website_url,
    m.next_election_date,
    m.elected_on,
    m.source_url,
    m.read_at
from mayor as m
join place as p on p.state_code = m.state_code and p.name_key = m.name_key
where p.same_name_places = 1
   or (p.population >= 20000 and p.same_name_large_places = 1)
order by p.jurisdiction_id, m.preference
