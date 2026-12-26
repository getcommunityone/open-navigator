-- #5272: every listing sharing a normalized (name, city, state_code) with a withheld private shelter
-- must also be withheld, and no withheld row may carry address, where_inside, latitude or longitude.
with norm as (
    select
        resource_id,
        location_withheld,
        address,
        where_inside,
        latitude,
        longitude,
        btrim(regexp_replace(lower(coalesce(name, '')), '[^a-z0-9]+', ' ', 'g')) as norm_name,
        btrim(regexp_replace(lower(coalesce(city, '')), '[^a-z0-9]+', ' ', 'g')) as norm_city,
        upper(btrim(coalesce(state_code, ''))) as norm_state
    from {{ ref('homeless_resource') }}
),
withheld_keys as (
    select distinct norm_name, norm_city, norm_state
    from norm
    where location_withheld
      and norm_name <> ''
      and norm_city <> ''
      and norm_state <> ''
),
unpropagated as (
    select n.resource_id
    from norm as n
    inner join withheld_keys as w
        on n.norm_name = w.norm_name
       and n.norm_city = w.norm_city
       and n.norm_state = w.norm_state
    where not coalesce(n.location_withheld, false)
),
leaked_location as (
    select resource_id
    from norm
    where location_withheld
      and (
          address is not null
          or where_inside is not null
          or latitude is not null
          or longitude is not null
      )
)
select resource_id from unpropagated
union all
select resource_id from leaked_location
