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
            -- #2555: "Baldwin Township" (Minnesota's township list) names a town, not a city
            when cleaned ~ '^township of | township$' then 'town'
            when cleaned ~ '^(city|town|village) of | (city|town|village)$' then 'city'
        end as kind_hint,
        replace(
            regexp_replace(
                regexp_replace(trim(cleaned),
                    '^(city|town|village|county|borough|township|municipality|parish) of ', ''),
                ' (county|parish|borough|city|township|town|village|municipality)$', ''),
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
                ' (county|parish|borough|city|township|town|village|municipality)$', ''),
            ' ', '') as name_key,
        (jurisdiction_type in ('municipality', 'county')) as preferred
    -- #2585: read int_jurisdictions, not the jurisdictions mart, because the mart now reads these matches
    -- through int_jurisdiction_websites. municipality = city, township = town.
    from {{ ref('int_jurisdictions') }}
    where jurisdiction_type in ('municipality', 'county', 'township')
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
          or (n.kind_hint = 'town' and j.jurisdiction_type = 'town'))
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
where p.link_host is null
