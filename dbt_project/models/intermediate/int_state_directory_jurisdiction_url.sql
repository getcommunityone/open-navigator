{{
  config(
    materialized='table',
    tags=['intermediate', 'jurisdictions', 'websites']
  )
}}

-- Website candidates for #2537: state directory links whose anchor text names exactly one county or city
-- ("Baldwin County", "County of Baldwin", "City of Foley", "Foley", "Town of X", "X Parish", "X Borough").
-- Match key = state_code + normalized name (+ county/city kind when the anchor says which). Ambiguous
-- anchors are dropped. Links to the directory's own host, social media and portal hosts (one host linked
-- for more than 5 jurisdictions in a state) are excluded.
-- Python mirror of the normalization: ingestion.state_directories.names.normalize_name.

with links as (
    select
        l.state_code::text as state_code,
        l.page_url,
        l.link_url,
        l.link_host,
        nullif(ltrim(l.source_gnis_id, '0'), '') as source_gnis_id,
        trim(l.anchor_text) as anchor_text,
        lower(regexp_replace(regexp_replace(coalesce(l.anchor_text, ''), '[.'']', '', 'g'), '[^a-zA-Z0-9]+', ' ', 'g')) as cleaned
    from {{ source('bronze', 'bronze_state_directory_link') }} l
    where l.anchor_text is not null
      and length(l.anchor_text) between 3 and 60
      and regexp_replace(lower(split_part(l.page_url, '/', 3)), '^www\.', '')
          <> regexp_replace(lower(coalesce(l.link_host, '')), '^www\.', '')
      and l.link_host !~ '(^|\.)(facebook|twitter|x|instagram|youtube|youtu|linkedin|tiktok|pinterest|nextdoor|flickr|google|bit)\.(com|be|ly)$'
      and l.link_url !~* '\.(pdf|docx?|xlsx?|jpe?g|png|gif|zip)(\?|$)'
),

normalized as materialized (
    select
        *,
        case
            when cleaned ~ '(^| )(county|parish)( |$)' then 'county'
            -- #2747: "Afton Township" / "Township of X" is a county subdivision, never the same-named city.
            when cleaned ~ '^(charter )?township of | (charter )?township$' then 'township'
            when cleaned ~ '^(city|town|village) of | (city|town|village)$' then 'city'
        end as kind_hint,
        replace(
            regexp_replace(
                regexp_replace(trim(cleaned),
                    '^(city|town|village|county|borough|township|municipality|parish) of ', ''),
                ' (county|parish|borough|city|town|village|municipality|charter township|township)$', ''),
            ' ', '') as name_key
    from links
),

jur as materialized (
    select
        jurisdiction_id,
        state_code::text as state_code,
        state as state_name,
        case jurisdiction_type when 'municipality' then 'city' when 'township' then 'town' else jurisdiction_type end
            as jurisdiction_type,
        replace(
            regexp_replace(
                regexp_replace(lower(regexp_replace(regexp_replace(name, '[.'']', '', 'g'), '[^a-zA-Z0-9]+', ' ', 'g')),
                    '^(city|town|village|county|borough|township|municipality|parish) of ', ''),
                ' (county|parish|borough|city|town|village|municipality)$', ''),
            ' ', '') as name_key,
        (jurisdiction_type in ('municipality', 'county')) as preferred
    -- #2585: read int_jurisdictions, not the jurisdictions mart, because the mart now reads these matches
    -- through int_jurisdiction_websites. municipality = city, township = town.
    from {{ ref('int_jurisdictions') }}
    where jurisdiction_type in ('municipality', 'county', 'township')
),

-- #2747: a source that gives the place's GNIS id (= Census ANSI code; the NY locality list) matches on it exactly.
-- A NY town and village often share a name ("Town of Ossining", "Village of Ossining"), which the name match below
-- would send to the village.
gnis_match as materialized (
    select n.*, i.jurisdiction_id, i.state as state_name, true as preferred, 1::bigint as n_pref, 1::bigint as n_all
    from normalized n
    join {{ ref('int_jurisdictions') }} i
      on i.state_code = n.state_code
     and ltrim(i.ansicode, '0') = n.source_gnis_id
     and i.jurisdiction_type in ('municipality', 'county', 'township')
    where n.source_gnis_id is not null
),

candidates as materialized (
    select n.*, j.jurisdiction_id, j.state_name, j.preferred
    from normalized n
    join jur j
      on j.state_code = n.state_code
     and j.name_key = n.name_key
     and length(n.name_key) >= 3
     and (n.kind_hint is null
          or (n.kind_hint = 'county' and j.jurisdiction_type = 'county')
          or (n.kind_hint = 'city' and j.jurisdiction_type in ('city', 'town'))
          or (n.kind_hint = 'township' and j.jurisdiction_type = 'town'))
    where n.source_gnis_id is null
),

-- unambiguous: exactly one preferred candidate, or no preferred and exactly one candidate
ranked as materialized (
    select
        c.*,
        count(*) filter (where preferred) over (partition by state_code, page_url, link_url, anchor_text) as n_pref,
        count(*) over (partition by state_code, page_url, link_url, anchor_text) as n_all
    from candidates c
),

unambiguous as materialized (
    select * from ranked
    where (n_pref = 1 and preferred) or (n_pref = 0 and n_all = 1)
    union all
    select * from gnis_match
),

-- #2555: a directory can link the wrong place (Pennsylvania's "Greene County" opened sullivancountypa.gov). A county's
-- link is dropped when its host names another county of the state and not its own.
other_countys_site as (
    select distinct u.jurisdiction_id, u.link_url
    from unambiguous u
    join jur own on own.jurisdiction_id = u.jurisdiction_id and own.jurisdiction_type = 'county'
    join jur other
      on other.state_code = u.state_code
     and other.jurisdiction_type = 'county'
     and other.jurisdiction_id <> u.jurisdiction_id
     and position(other.name_key || 'county' in regexp_replace(lower(u.link_host), '[^a-z0-9]', '', 'g')) > 0
    where position(own.name_key in regexp_replace(lower(u.link_host), '[^a-z0-9]', '', 'g')) = 0
),

portal_hosts as (
    select state_code, link_host
    from unambiguous
    group by 1, 2
    having count(distinct jurisdiction_id) > 5
)

select distinct
    u.jurisdiction_id,
    u.state_code,
    u.state_name as state,
    u.link_url as url,
    u.anchor_text,
    u.page_url,
    'state_directory'::text as source
from unambiguous u
left join portal_hosts p on p.state_code = u.state_code and p.link_host = u.link_host
left join other_countys_site o on o.jurisdiction_id = u.jurisdiction_id and o.link_url = u.link_url
where p.link_host is null
  and o.link_url is null
