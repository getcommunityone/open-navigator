{%- set topic_limit = var('edition_topic_limit', 10) | int -%}
-- #3511: a county roll-up contains its towns', cities' and school districts' lines (weekly-edition-design.md, Tests).
-- For every line in a place edition whose county roll-up for the same week was published in the same run, the
-- roll-up has the same line (section and source), naming the place as the government it came from.
-- Editions published in different runs are skipped: a roll-up published earlier never changes.
-- #3518: topics are capped per edition ({{ topic_limit }}, edition_topic_limit), across all of a roll-up's
-- governments, so a place's topic line may be missing from its roll-up only when the roll-up's topics are full.
select pi.weekly_edition_item_id, pc.county_jurisdiction_id
from {{ ref('weekly_edition_item') }} as pi
inner join {{ ref('weekly_edition') }} as pe
    on pe.jurisdiction_id = pi.jurisdiction_id and pe.week_start = pi.week_start and pe.edition_kind = 'place'
inner join {{ ref('place_county') }} as pc on pc.jurisdiction_id = pi.jurisdiction_id
inner join {{ ref('weekly_edition') }} as ce
    on ce.jurisdiction_id = pc.county_jurisdiction_id and ce.week_start = pi.week_start
   and ce.edition_kind = 'county_rollup' and ce.published_at = pe.published_at
where not exists (
    select 1
    from {{ ref('weekly_edition_item') }} as ci
    where ci.jurisdiction_id = ce.jurisdiction_id
      and ci.week_start = ce.week_start
      and ci.section = pi.section
      and ci.source_id = pi.source_id
      and ci.from_jurisdiction_id = pi.jurisdiction_id
)
  and (
        pi.section <> 'topics'
        or (
            select count(*)
            from {{ ref('weekly_edition_item') }} as ct
            where ct.jurisdiction_id = ce.jurisdiction_id and ct.week_start = ce.week_start and ct.section = 'topics'
        ) < {{ topic_limit }}
  )
