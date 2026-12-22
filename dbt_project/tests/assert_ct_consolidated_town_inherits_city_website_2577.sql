{{ config(severity='error') }}

/*
#2577: Connecticut's consolidated city-towns (FUNCSTAT C townships such as Bridgeport)
inherit the same-named municipality's website when they have no website row of their own.

Output: one row per failed check.
*/

with bridgeport_town as (
    select jurisdiction_id
    from {{ ref('jurisdictions') }}
    where state_code = 'CT'
      and name = 'Bridgeport'
      and jurisdiction_type = 'town'
      and funcstat = 'C'
      and is_government
),

bridgeport_city as (
    select website_url
    from {{ ref('jurisdictions') }}
    where state_code = 'CT'
      and name = 'Bridgeport'
      and jurisdiction_type = 'city'
      and is_government
      and nullif(trim(website_url), '') is not null
)

select 'bridgeport_ct_town_missing_inherited_website' as check_name
where exists (select 1 from bridgeport_town)
  and exists (select 1 from bridgeport_city)
  and not exists (
      select 1
      from {{ ref('jurisdictions') }} as j
      inner join bridgeport_city as c
          on nullif(trim(j.website_url), '') = nullif(trim(c.website_url), '')
      where j.state_code = 'CT'
        and j.name = 'Bridgeport'
        and j.jurisdiction_type = 'town'
        and j.funcstat = 'C'
  )
