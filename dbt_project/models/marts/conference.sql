{{ config(materialized='table', tags=['marts', 'conference']) }}

/*
    conference (#2181): homelessness and housing conferences listed by CoC Alliance, one row per conference
    edition (PK conference_id = md5('cocalliance|' || name || '|' || start_date)).

    jurisdiction_id / latitude / longitude: city + state_code matched to OUR jurisdictions mart (city or town of
    that name in that state; the most populous when several share a name; "St."/"Saint" and "Ft."/"Fort" are
    folded). No external geocoder. Null when the page gives no city or no jurisdiction matches.

    scope: the source carries no scope field, so it is derived: 'national' when the title or organizer says
    "national", or the event is in DC (a federal-policy venue); else 'state'.
*/

with conf as (
    select * from {{ ref('stg_cocalliance__conference') }}
),

place as (
    select
        jurisdiction_id,
        state_code,
        latitude::double precision  as latitude,
        longitude::double precision as longitude,
        {{ conference_city_key('name') }} as city_key,
        row_number() over (
            partition by state_code, {{ conference_city_key('name') }}
            order by population desc nulls last, jurisdiction_id
        ) as rn
    from {{ ref('jurisdictions') }}
    where jurisdiction_type in ('city', 'town')
      and latitude is not null
)

select
    md5('cocalliance|' || c.conference_name || '|' || c.start_date::text)  as conference_id,
    c.conference_name,
    c.organizer_name,
    c.start_date,
    c.end_date,
    c.venue_name,
    c.city,
    c.state_code,
    {{ state_code_to_name('c.state_code') }}::text                          as state,
    case when c.conference_name ~* '\mnational\M' or c.organizer_name ~* '\mnational\M' or c.state_code = 'DC'
         then 'national' else 'state' end                                    as scope,
    c.website_url,
    c.source_url,
    'CoC Alliance'::text                                                     as source_name,
    p.jurisdiction_id,
    p.latitude,
    p.longitude,
    c.scraped_at
from conf c
left join place p
    on p.rn = 1
   and p.state_code = c.state_code
   and p.city_key = {{ conference_city_key('c.city') }}
