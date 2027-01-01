{{ config(materialized='table', tags=['marts', 'open_data']) }}

/* Open data: councils, commissions and boards (#5964). Grain: one row per body. A narrower copy of governing_body.

   A body needs a record of its name: a list of bodies (CivicPatch, a Legistar calendar), or the government's own meeting
   portal or documents. Left out:
   - a name that is only the usual one for its state and type (name_source 'default');
   - a name known only from video titles: a title can hold a resident's full name, and a channel's videos are sometimes
     filed under another town, which gave Quincy the Select Board of Norfolk;
   - a name that isn't a public body's: a meeting, a staff office or a test entry;
   - a row whose labels contradict its name, until governing_body has them right;
   - the same body written two ways. */
with named as (
    select
        g.governing_body_id, g.body_type,
        -- some calendars put the county's initials first: "KC Energy Committee" for Kane County
        case when p.jurisdiction_type = 'county' and lower(g.body_name) like left(split_part(lower(p.display_name), ' ', 1), 1) || 'c %'
             then regexp_replace(g.body_name, '^\S+ ', '') else g.body_name end as body_name,
        g.body_group, g.is_primary,
        p.jurisdiction_id, p.ocd_id, p.geoid, p.fips, p.state_code, p.state,
        -- the words of the name in alphabetical order, without the place's own name and the small words
        (
            select string_agg(distinct word, ' ' order by word)
            from regexp_split_to_table(lower(replace(lower(g.body_name), lower(p.display_name), ' ')), '[^a-z0-9]+') as word
            where word not in ('', 'a', 'and', 'city', 'for', 'of', 'on', 'the')
        ) as name_words
    from {{ ref('governing_body') }} as g
    inner join {{ ref('us_local_jurisdictions_portals') }} as p on p.jurisdiction_id = g.jurisdiction_id
    where (
        g.name_source = 'source'
        or (
            g.name_source = 'observed'
            and exists (
                select 1 from {{ ref('meeting_body') }} as mb
                where mb.governing_body_id = g.governing_body_id and mb.source in ('platform', 'document')
            )
        )
    )
      and g.body_type <> 'legislature_chamber'
      and {{ is_public_body_name('g.body_name') }}
      -- a committee of the council's own members isn't the council, and the council isn't just another board
      and not (g.is_primary and g.body_name ~* 'committee')
      and not (not g.is_primary and g.body_name ~* '^(city|county|metropolitan|town|village) council$|^board of legislators$')
      and not (g.body_type <> 'committee' and g.body_name ~* '^(sub)?committee |committee$' and not g.is_primary)
      and not (g.body_group = 'special_district' and g.body_name ~* 'code|appeals|pension|police|workgroup|review|committee')
      -- a county's body isn't a city's, unless the two share it
      and not (
          p.jurisdiction_type in ('city', 'town', 'school_district')
          and g.body_name ~* '\ycounty\y' and g.body_name !~* 'city[- ]county'
      )
      -- a document title cut short: "Marshall County Alabama Commission"
      and strpos(lower(g.body_name), 'county ' || lower(p.state)) = 0
      and not exists (
          select 1 from {{ ref('open_data_left_out') }} as x 
          where (x.what = 'bodies' and x.jurisdiction_id = p.jurisdiction_id)
             or (x.what = 'body' and x.governing_body_id = g.governing_body_id)
      )
),

once as (
    select distinct on (jurisdiction_id, name_words) *
    from named
    order by jurisdiction_id, name_words, is_primary desc, length(body_name), governing_body_id
)

select
    governing_body_id::text as governing_body_id,
    jurisdiction_id::text   as jurisdiction_id,
    ocd_id::text            as ocd_id,
    geoid::text             as geoid,
    fips::text              as fips,
    state_code::text        as state_code,
    state::text             as state,
    body_name::text         as body_name,
    body_type::text         as body_type,
    body_group::text        as body_group,
    is_primary::boolean     as is_primary
from once
