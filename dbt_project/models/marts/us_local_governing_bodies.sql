{{ config(materialized='table', tags=['marts', 'open_data']) }}

/* Open data: councils, commissions and boards (#5964). Grain: one row per body. A narrower copy of governing_body.
   A body whose name is only the usual one for its state and type (name_source 'default') is left out: no record names
   it. So is one whose name was only guessed from video titles: such a title can hold a resident's full name. And so is a
   name that isn't a public body's: a meeting, a staff office or a test entry on a vendor calendar. */
select
    g.governing_body_id::text as governing_body_id,
    p.jurisdiction_id::text   as jurisdiction_id,
    p.ocd_id::text            as ocd_id,
    p.geoid::text             as geoid,
    p.fips::text              as fips,
    p.state_code::text        as state_code,
    p.state::text             as state,
    g.body_name::text         as body_name,
    g.body_type::text         as body_type,
    g.body_group::text        as body_group,
    g.is_primary::boolean     as is_primary
from {{ ref('governing_body') }} as g
inner join {{ ref('us_local_jurisdictions_portals') }} as p on p.jurisdiction_id = g.jurisdiction_id
where g.name_source in ('observed', 'source')
  and g.body_type <> 'legislature_chamber'
  and {{ is_public_body_name('g.body_name') }}
  and (
      g.name_source = 'source'
      or exists (
          select 1 from {{ ref('meeting_body') }} as mb
          where mb.governing_body_id = g.governing_body_id
            -- a 'generic_' pattern keeps the title's own words; the others give a fixed name such as City Council
            and (mb.source <> 'youtube' or mb.pattern_id not like 'generic%')
      )
  )
