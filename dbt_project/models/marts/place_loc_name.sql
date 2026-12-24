{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'place_loc_name'],
        contract={'enforced': true}
    )
}}

/*
    place_loc_name (#4756): a place's Library of Congress name heading, one row per jurisdiction, such as
    "Courtland (Ala.)" or "Riverside County (Calif.)". Libraries and the Internet Archive catalogue government
    documents under these headings, so the heading lets us match those documents to our places.

    - The ID comes from the place's Wikidata item (P244, stg_wikidata__place_loc_id); the heading from the ID's own
      record on id.loc.gov (stg_loc__name_authority), never from a model.
    - A county joins on its 5-digit geoid, a city on its 7-digit Census place geoid, as place_nickname. A town or
      township (#4839) joins on its state and 5-digit Census code when no city has that code and only one town in the
      state does. Its name must match the heading's too, because Wikidata mixes up some neighbouring townships.
    - The heading must be in the place's own state: Wikidata gives Berry, Alabama the record "Berry (France)" (#4839).
    - When Wikidata gives a place more than one ID that resolves, the lowest ID is used, so the choice is stable, and
      the rest are listed in other_loc_ids.
*/

with ids as (
    select i.wikidata_id, i.loc_id, i.geoid, i.place_kind, a.loc_name, a.loc_url, a.fetched_at
    from {{ ref('stg_wikidata__place_loc_id') }} i
    join {{ ref('stg_loc__name_authority') }} a on a.loc_id = i.loc_id
    where i.geoid is not null
),

-- How the Library of Congress shortens each state in a heading, without the last full stop (headings vary in it).
heading_state (state_code, loc_state) as (
    values ('AL', 'Ala'), ('AK', 'Alaska'), ('AZ', 'Ariz'), ('AR', 'Ark'), ('CA', 'Calif'), ('CO', 'Colo'), ('CT', 'Conn'),
           ('DE', 'Del'), ('DC', 'D.C'), ('FL', 'Fla'), ('GA', 'Ga'), ('HI', 'Hawaii'), ('ID', 'Idaho'), ('IL', 'Ill'),
           ('IN', 'Ind'), ('IA', 'Iowa'), ('KS', 'Kan'), ('KY', 'Ky'), ('LA', 'La'), ('ME', 'Me'), ('MD', 'Md'),
           ('MA', 'Mass'), ('MI', 'Mich'), ('MN', 'Minn'), ('MS', 'Miss'), ('MO', 'Mo'), ('MT', 'Mont'), ('NE', 'Neb'),
           ('NV', 'Nev'), ('NH', 'N.H'), ('NJ', 'N.J'), ('NM', 'N.M'), ('NY', 'N.Y'), ('NC', 'N.C'), ('ND', 'N.D'),
           ('OH', 'Ohio'), ('OK', 'Okla'), ('OR', 'Or'), ('PA', 'Pa'), ('PR', 'P.R'), ('RI', 'R.I'), ('SC', 'S.C'),
           ('SD', 'S.D'), ('TN', 'Tenn'), ('TX', 'Tex'), ('UT', 'Utah'), ('VT', 'Vt'), ('VA', 'Va'), ('WA', 'Wash'),
           ('WV', 'W. Va'), ('WI', 'Wis'), ('WY', 'Wyo')
),

place as (
    select jurisdiction_id, geoid, jurisdiction_category, name, state_code, state_name
    from {{ ref('jurisdictions') }}
    where jurisdiction_category in ('county', 'municipality', 'township')
),

-- A town's geoid has its county in the middle (2 + 3 + 5 digits). Wikidata gives the state and the last five.
town as (
    select t.jurisdiction_id, t.name, t.state_code, t.state_name, t.short_geoid
    from (
        select p.*, left(p.geoid, 2) || right(p.geoid, 5) as short_geoid,
               count(*) over (partition by left(p.geoid, 2), right(p.geoid, 5)) as same_code
        from place as p
        where p.jurisdiction_category = 'township'
    ) as t
    where t.same_code = 1
      and not exists (select 1 from place as m where m.jurisdiction_category = 'municipality' and m.geoid = t.short_geoid)
),

candidate as (
    select p.jurisdiction_id, p.state_code, p.state_name, n.wikidata_id, n.loc_id, n.loc_name, n.loc_url, n.fetched_at
    from ids n
    join place p
        on p.geoid = n.geoid
       and p.jurisdiction_category = case n.place_kind when 'county' then 'county' when 'city' then 'municipality' end
    union all
    select t.jurisdiction_id, t.state_code, t.state_name, n.wikidata_id, n.loc_id, n.loc_name, n.loc_url, n.fetched_at
    from ids n
    join town t on t.short_geoid = n.geoid
    cross join lateral (
        select {{ loc_name_letters("t.name") }} as ours, {{ loc_name_letters("split_part(n.loc_name, ' (', 1)") }} as theirs
    ) as w
    where n.place_kind = 'city'
      and (starts_with(w.ours, w.theirs) or starts_with(w.theirs, w.ours))
),

matched as (
    select c.jurisdiction_id, c.wikidata_id, c.loc_id, c.loc_name, c.loc_url, c.fetched_at
    from candidate as c
    left join heading_state as h on h.state_code = c.state_code
    -- "Perry (Monroe County, Ohio : Township)" -> "Ohio". A few headings write the state's name out with no brackets.
    where h.loc_state = rtrim(regexp_replace(
              split_part(substring(c.loc_name from '\(([^()]*)\)[^()]*$'), ' : ', 1), '^.*,\s*', ''), '. ')
       or c.loc_name ~ (',\s*' || c.state_name || '$')
),

chosen as (
    select distinct on (jurisdiction_id) jurisdiction_id, wikidata_id, loc_id, loc_name, loc_url, fetched_at
    from matched
    order by jurisdiction_id, loc_id, wikidata_id
),

others as (
    select m.jurisdiction_id, array_agg(distinct m.loc_id order by m.loc_id) as other_loc_ids
    from matched m
    join chosen c on c.jurisdiction_id = m.jurisdiction_id and m.loc_id <> c.loc_id
    group by m.jurisdiction_id
)

select
    c.jurisdiction_id::text                                          as jurisdiction_id,
    c.loc_name::text                                                 as loc_name,
    c.loc_id::text                                                   as loc_id,
    c.loc_url::text                                                  as loc_url,
    coalesce(o.other_loc_ids, array[]::text[])::text[]               as other_loc_ids,
    c.wikidata_id::text                                              as wikidata_id,
    c.fetched_at::timestamptz                                        as fetched_at
from chosen c
left join others o on o.jurisdiction_id = c.jurisdiction_id
