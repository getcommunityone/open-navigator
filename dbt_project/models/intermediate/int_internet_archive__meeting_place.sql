{{ config(materialized='table', tags=['intermediate', 'internet_archive'], indexes=[{'columns': ['identifier'], 'unique': true}]) }}

/*
    int_internet_archive__meeting_place (#5699): the government an archive.org meeting belongs to, read from its own title and tags.

    GRAIN: one row per archive.org identifier that gets a government. PK identifier. No row means we can't tell, and the item stays
    unplaced: a meeting under the wrong town is worse than a missing one.

    Every item of the Community Media collection carries its station's city and state as tags. In this order:

      source_channel  the uploader has 3 or more recordings we already hold from YouTube, and all of them are one government's. Checked
                    on 7,908 recordings held back from the rule: 99.2% belong to that government. A title that names another
                    government still wins.
      title         the title names one government of that state: "Mariemont Village Council 7/28/25", "City of Reading, PA",
                    "Riley County Commission". It wins over the station, because a station also records its neighbours.
      own_channel   no other government in the title, and the item is tagged "Government Access TV": the government's own channel.
      station_town  the same on a public access station, and every word of the title is an ordinary one ("Planning Board 01.27.25").
                    A word used by fewer than 12 uploaders may be a neighbour's name we don't know, so such a title is left out.

    Never placed: school and youth meetings (minors), candidate events (we take no side), shows and ceremonies, state legislatures,
    and Open Publica's own uploads, which come from Open Publica (#2190).
*/

{%- set body = "city|town|village|township|borough|common|select|selectboard|selectmen|selectpersons|board|planning|plan|zoning|council|commission|commissioners|conservation|finance|aldermen|trustees|metro|metropolitan|municipal|mayor|committee|development|redevelopment|design|historic|historical|housing|recreation|economic" %}

with items as materialized (
    select m.identifier, btrim(m.creator) as creator, m.channel_prefix, m.title, i.subjects, 'Government Access TV' = any(i.subjects) as is_own_channel
    from {{ ref('stg_bronze_internet_archive_item') }} as m
    join {{ source('bronze', 'bronze_internet_archive_item') }} as i on i.identifier = m.identifier
    where nullif(btrim(m.creator), '') is not null and m.creator <> 'OpenPublica'
      and m.title ~* '\m(council|committee|commission|commissioners|board|authority|hearing|briefing|select\s?board|selectmen|aldermen|trustees|town meeting)\M'
      and m.title !~* '\m(school|schools|education|student|students|youth|teen|teens|kids|children|university|college|candidate|candidates|debate|league of women|swearing|inauguration|ceremony|theater|theatre|concert|parade|festival|awards|graduation|worship|senate|house of representatives|house committee|conference committee|legislature|legislative|assembly)\M'
),

governments as materialized (
    select j.jurisdiction_id, j.state_code, j.jurisdiction_type as kind, coalesce(j.population, 0) as population,
           lower(regexp_replace(regexp_replace(j.name, '\s+(town|city|village|township|charter township|borough|county|parish)$', '', 'i'), '^nashville-davidson.*', 'nashville', 'i')) as town
    from {{ ref('jurisdictions') }} as j
    where j.is_government and j.jurisdiction_type in ('city', 'town', 'county')
),

state_names as (
    select lower(state_name) as name, state_code from {{ ref('jurisdictions') }} where jurisdiction_type = 'state'
    union select lower(state_code), state_code from {{ ref('jurisdictions') }} where jurisdiction_type = 'state' and state_code not in ('IN', 'OR', 'ME', 'OK', 'HI')
),

tags as materialized (
    select i.identifier, lower(btrim(t)) as tag, regexp_replace(lower(btrim(t)), '^(city|town|village|township) of |,? [a-z]{2}$', '', 'g') as town
    from items as i cross join lateral unnest(i.subjects) as t
),

item_state as materialized (
    select t.identifier, min(s.state_code) as state_code
    from tags as t join state_names as s on s.name = t.tag
    group by t.identifier
    having count(distinct s.state_code) = 1
),

-- ---- the title: a government's name right before a body's name, or after "City of" ----
title_words as materialized (
    select i.identifier, i.creator, s.state_code,
           regexp_split_to_array(btrim(regexp_replace(i.title, '[^[:alnum:].''’&-]+', ' ', 'g')), ' ') as w
    from items as i
    join item_state as s using (identifier)
),

-- every run of one to three words that starts with a capital; joined at once to the names of the state, so it is never stored
phrases as (
    select t.identifier, t.state_code, a.n as starts, k.size,
           lower(rtrim(array_to_string(t.w[a.n : a.n + k.size - 1], ' '), '.')) as town,
           lower(t.w[a.n + k.size]) as next_word, lower(t.w[a.n - 1]) as word_before, lower(t.w[a.n - 2]) as two_before
    from title_words as t
    cross join lateral generate_subscripts(t.w, 1) as a (n)
    cross join generate_series(1, 3) as k (size)
    where t.w[a.n] ~ '^[A-Z]' and a.n + k.size - 1 <= cardinality(t.w)
),

title_towns as (
    select p.identifier, g.town, g.kind = 'county' as is_county, p.starts, p.size,
           -- "East Hampton Town Board" is East Hampton's, not Hampton's: the longest name that covers a word wins
           max(p.size) over (partition by p.identifier, p.starts + p.size) as longest_there
    from phrases as p
    join governments as g on g.state_code = p.state_code and g.town = p.town
     and case when g.kind = 'county' then p.next_word in ('county', 'parish') or (p.word_before = 'of' and p.two_before = 'county')
              else p.next_word ~ '^({{ body }})$' or (p.word_before = 'of' and p.two_before in ('city', 'town', 'village', 'township', 'borough')) end
    -- "Mitchell Park Board" and "Urban Forest Committee" don't name the places called Park and Forest City
    where (p.town not in ('city', 'town', 'village', 'council', 'board', 'union', 'commission', 'mission', 'center', 'public', 'special',
                          'park', 'lake', 'forest', 'water', 'beach', 'harbor', 'river', 'police', 'fire', 'library', 'community', 'media')
           or p.next_word in ('county', 'parish') or p.word_before = 'of')
      -- "New Lenox Village Board" is not Lenox's
      and coalesce(p.word_before, '') !~ '^(new|north|south|east|west|old|upper|lower|lake|fort|ft|mount|mt|saint|st|san|santa|port|glen|grand|el|la|los|las|big|little|great)\.?$'
),

from_title as materialized (
    select identifier, min(town) as town, bool_or(is_county) as is_county
    from title_towns
    where size = longest_there
    group by identifier
    having count(distinct (town, is_county)) = 1
),

several_in_title as (
    select identifier from title_towns where size = longest_there group by identifier having count(distinct (town, is_county)) > 1
),

-- ---- the station: the one town, or the one county, among its tags ----
tagged as (
    select t.identifier, g.town, false as is_county
    from tags as t
    join item_state as s on s.identifier = t.identifier
    join governments as g on g.state_code = s.state_code and g.town = t.town and g.kind <> 'county'
    where t.tag not in (select name from state_names)
    union
    select t.identifier, g.town, true
    from tags as t
    join item_state as s on s.identifier = t.identifier
    join governments as g on g.state_code = s.state_code and g.kind = 'county'
     and g.town = regexp_replace(regexp_replace(t.tag, ' (county|parish)$', ''), '^county of ', '')
    where t.tag ~ '( (county|parish)$|^county of )'
),

from_tags as materialized (
    select identifier, min(town) as town, bool_or(is_county) as is_county
    from tagged
    group by identifier
    having count(*) = 1
),

-- a station whose titles name two governments films both, so "Planning Board" alone doesn't say whose it is
films_several as (
    select i.creator
    from from_title as f join items as i using (identifier)
    group by i.creator
    having count(distinct (f.town, f.is_county)) > 1
),

-- ---- the channel: every one of its recordings that we already hold from YouTube belongs to one government ----
channel_known as (
    select btrim(i.creator) as creator, i.channel_prefix, min(coalesce(j.governing_jurisdiction_id, j.jurisdiction_id)) as jurisdiction_id,
           min(j.state_code) as state_code, bool_or(j.jurisdiction_type ~* 'school') as is_school
    from {{ ref('stg_bronze_internet_archive_item') }} as i
    join {{ ref('meeting_video_jurisdiction') }} as v on v.video_id = i.youtube_video_id
    join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = v.jurisdiction_id
    where nullif(btrim(i.creator), '') is not null and i.creator <> 'OpenPublica'
      and coalesce(i.state_code, j.state_code) = j.state_code
    group by 1, 2
    having count(distinct i.identifier) >= 3 and count(distinct coalesce(j.governing_jurisdiction_id, j.jurisdiction_id)) = 1
),

-- ---- the ordinary words of these titles ----
title_word as materialized (
    select distinct t.identifier, t.creator, lower(rtrim(x, '.')) as word, x ~ '^[A-Z][[:alpha:]''’.-]+$' as is_name_like
    from title_words as t cross join lateral unnest(t.w) as x
    where x ~ '[[:alpha:]]{2}'
),

plain_words as (
    select word from title_word group by word having count(distinct creator) >= 12
),

unknown_word as materialized (
    select distinct w.identifier
    from title_word as w
    join items as i using (identifier)
    left join plain_words as p on p.word = w.word
    where w.is_name_like and p.word is null
      and position(w.word in lower(i.creator || ' ' || array_to_string(i.subjects, ' '))) = 0
),

-- "Essex Development Review Board" on Burlington's channel: another town of the state is in the title, so the channel can't decide
names_another as materialized (
    select distinct w.identifier
    from title_word as w
    join item_state as s on s.identifier = w.identifier
    join governments as g on g.state_code = s.state_code and g.town = w.word and g.kind <> 'county'
    left join from_tags as f on f.identifier = w.identifier
    left join plain_words as p on p.word = w.word
    where w.is_name_like and length(w.word) > 3 and p.word is null and position(w.word in coalesce(f.town, '')) = 0
),

named as (
    select i.identifier, i.title, i.creator, s.state_code, coalesce(ft.town, fs.town) as town,
           case when ft.identifier is not null then ft.is_county else fs.is_county end as is_county,
           case when ft.identifier is not null then 'title' when i.is_own_channel then 'own_channel' else 'station_town' end as basis
    from items as i
    join item_state as s using (identifier)
    left join from_title as ft using (identifier)
    left join from_tags as fs using (identifier)
    where coalesce(ft.town, fs.town) is not null
      and not exists (select 1 from several_in_title as x where x.identifier = i.identifier)
      and (ft.identifier is not null or (
          -- a school district's channel is not the town's
          i.creator !~* '\m(schools?|isd|usd|csd|education|college|university|dmps|lcs)\M'
          and not exists (select 1 from names_another as x where x.identifier = i.identifier)
          -- "South Burlington Development Review Board" on Burlington's station is South Burlington's
          and not exists (select 1 from unnest(array['new', 'north', 'south', 'east', 'west', 'old', 'upper', 'lower', 'lake', 'fort', 'mount', 'port']) as x (prefix)
                          where position(x.prefix || ' ' || fs.town in lower(i.title)) > 0) and
          -- a county's or the state's business is not the town's that the station is in
          (i.title !~* '\m(county|parish|state|regional|district)\M' or fs.is_county)
          and (i.is_own_channel or not exists (select 1 from unknown_word as u where u.identifier = i.identifier))
          and (i.is_own_channel or i.creator not in (select creator from films_several))
      ))
),

-- ---- a town and a city with one name in one state: the body says which, else one that is three times the other ----
candidates as (
    select n.identifier, n.basis, g.jurisdiction_id, g.population,
           (case when g.kind = 'town' then n.title ~* '\m(select\s?board|selectmen|selectpersons|town board|town council|town meeting|town of|township)\M' or n.creator ~* '\m(town|township) of\M'
                 when g.kind = 'city' then n.title ~* '\m(city council|common council|aldermen|city of|city commission|village)\M' or n.creator ~* '\m(city|village) of\M'
                 else false end)::int as is_said,
           count(*) over (partition by n.identifier) as n_same_name,
           max(g.population) over (partition by n.identifier) as largest
    from named as n
    join governments as g on g.state_code = n.state_code and g.town = n.town and (g.kind = 'county') = n.is_county
),

ranked as (
    select *, sum(is_said) over (partition by identifier) as n_said,
           count(*) filter (where population * 3 > largest) over (partition by identifier) as n_as_large
    from candidates
),

by_name as (
    select identifier, jurisdiction_id, basis
    from ranked
    where n_same_name = 1
       or (n_said = 1 and is_said = 1)
       or (n_said <> 1 and n_as_large = 1 and population = largest)
),

by_channel as (
    select i.identifier, c.jurisdiction_id
    from items as i
    join channel_known as c on c.creator = i.creator and c.channel_prefix is not distinct from i.channel_prefix
    left join item_state as s on s.identifier = i.identifier
    left join by_name as n on n.identifier = i.identifier
    -- the YouTube record can be wrong too: the channel gives way when the station's tags name another state, when its own name
    -- is the tagged town's, or when it would file a town's committee under the school district
    where coalesce(s.state_code, c.state_code) = c.state_code
      and (n.jurisdiction_id is null or n.jurisdiction_id = c.jurisdiction_id
           or not ((c.is_school and i.creator !~* '\m(schools?|isd|usd|csd|education)\M') or position((select g.town from governments as g where g.jurisdiction_id = n.jurisdiction_id) in lower(i.creator)) > 0))
      and not exists (select 1 from several_in_title as x where x.identifier = i.identifier)
)

select coalesce(n.identifier, c.identifier)::text as identifier,
       (case when n.basis = 'title' or c.identifier is null then n.jurisdiction_id else c.jurisdiction_id end)::text as jurisdiction_id,
       (case when n.basis = 'title' or c.identifier is null then n.basis else 'source_channel' end)::text as match_method
from by_name as n
full join by_channel as c on c.identifier = n.identifier
