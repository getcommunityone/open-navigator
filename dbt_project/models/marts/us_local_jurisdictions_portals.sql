{{ config(materialized='table', tags=['marts', 'open_data']) }}

/* Open data: governments with at least one link that worked when we last opened it (#5964).
   Grain: one row per government. A narrower copy of jurisdictions, plus its county and its meeting sources.

   Only a link that worked is shown, and verified_date is the oldest check among the links shown, so the row never looks
   fresher than its stalest link. ocd_id is the division inside the Open States jurisdiction id, never built from a
   name. */
with source_kind as (
    select
        jurisdiction_id, platform, url, last_ok_at,
        platform in ('youtube', 'vimeo', 'boxcast', 'cablecast', 'townhallstreams', 'swagit') as is_video
    from {{ ref('jurisdiction_meeting_source') }}
    where last_status = 'ok' and last_ok_at is not null
      -- one meeting's recording is neither a portal nor an archive
      and platform not in ('zoom_recording', 'facebook_video')
),

latest_source as (
    select distinct on (jurisdiction_id, is_video) *
    from source_kind
    order by jurisdiction_id, is_video, last_ok_at desc, url
),

-- the last check of each address itself; one of another address (a neighbour's site, an old one) says nothing about it.
-- A site on a government domain that answers "no automated visits" is up, and nobody else can hold that name.
-- When a site won't answer us at all, archive.org's recent copy that names the place stands in (source archive_named), and
-- the row carries the copy's date, not the day we looked.
address_check as materialized (
    select distinct on (jurisdiction_id, {{ bare_url('url') }})
        jurisdiction_id, {{ bare_url('url') }} as address, final_url,
        case
            when source = 'archive_named' then (substring(error from '[0-9]{4}-[0-9]{2}-[0-9]{2}') || ' 00:00+00')::timestamptz
            else checked_at
        end as checked_at,
        is_working or source = 'archive_named' or ({{ is_government_domain('url') }} and coalesce(status_code in (401, 403, 406, 429), false)) as is_working
    from {{ ref('stg_jurisdiction_url_check') }} as stg_jurisdiction_url_check
    where is_checked or error = 'host_blocked'
    order by jurisdiction_id, {{ bare_url('url') }}, stg_jurisdiction_url_check.checked_at desc
),

-- the last time we read the page itself. Somebody else can buy a lapsed address, and only the page shows it, so the page
-- has to name the place and read like its government's (source page_named). An ordinary check just asks whether the address
-- answers, so it never counts here; nor does a page we couldn't read, such as a bot check.
page_check as materialized (
    select distinct on (jurisdiction_id, {{ bare_url('url') }})
        jurisdiction_id, {{ bare_url('url') }} as address,
        (is_working and source = 'page_named') or source = 'archive_named' as is_working
    from {{ ref('stg_jurisdiction_url_check') }}
    where is_checked and source in ('page_read', 'page_named', 'archive_read', 'archive_named')
    order by jurisdiction_id, {{ bare_url('url') }}, checked_at desc
),

-- each place with its county's name, as it would stand in an address
place as materialized (
    select
        j.jurisdiction_id, j.jurisdiction_type, j.state_code, j.display_name, j.website_url,
        {{ bare_url('j.website_url') }} as address,
        -- "Huron" and "Huron Charter" are one name: an address holding huron can be either's
        regexp_replace(regexp_replace(lower(j.display_name), ' (charter|township|charter township)$', ''), '[^a-z]', '', 'g') as squashed_name,
        -- Census status: merged with another government (C), a stand-in (F), inactive (I), no government (N), statistics only (S)
        coalesce(j.funcstat, 'A') not in ('C', 'F', 'I', 'N', 'S') as is_separate,
        regexp_replace(regexp_replace(lower(county.display_name), ' (county|parish|borough)$', ''), '[^a-z]', '', 'g') as county_word
    from {{ ref('jurisdictions') }} as j
    left join {{ ref('jurisdiction_county') }} as jc on jc.jurisdiction_id = j.jurisdiction_id
    left join {{ ref('jurisdictions') }} as county on county.geoid = jc.county_geoid and county.jurisdiction_type = 'county'
),

-- cities and towns of one state with one name
namesake as materialized (
    select a.jurisdiction_id, b.jurisdiction_id as other_id, a.jurisdiction_type = b.jurisdiction_type as same_type
    from place as a
    inner join place as b
        on b.state_code = a.state_code and lower(b.display_name) = lower(a.display_name) and b.jurisdiction_id <> a.jurisdiction_id
    where a.jurisdiction_type in ('city', 'town') and b.jurisdiction_type in ('city', 'town')
),

-- who gives each address. A government's own website address is a public fact, so it counts whoever's list we found it in
-- (owner, 2026-12-31). The source only says how sure we can be that the address is this government's.
address_source as materialized (
    select
        jurisdiction_id,
        {{ bare_url('website_url') }} as address,
        bool_or(website_source in ('gsa', 'census_cog', 'nces_directory', 'override', 'owner_lookup')) as is_registry,
        count(distinct website_source) as source_count
    from {{ ref('int_jurisdiction_websites') }}
    where jurisdiction_id is not null and website_url is not null
    group by 1, 2
),

-- every address some source gives to a place's namesake, unless the address is plainly this place's
namesake_address as materialized (
    select distinct n.jurisdiction_id, other.address
    from namesake as n
    inner join address_source as other on other.jurisdiction_id = n.other_id
    inner join place as me on me.jurisdiction_id = n.jurisdiction_id
    inner join place as them on them.jurisdiction_id = n.other_id
    where not {{ has_the_better_claim('other.address', 'me', 'them') }}
),

-- the government's own main site, as far as we can tell without reading it
own_site as materialized (
    select j.jurisdiction_id, j.jurisdiction_type, j.state_code, a.address, w.checked_at
    from place as j
    inner join address_check as w on w.jurisdiction_id = j.jurisdiction_id and w.address = j.address
    inner join address_source as a on a.jurisdiction_id = j.jurisdiction_id and a.address = w.address
    left join page_check as page on page.jurisdiction_id = j.jurisdiction_id and page.address = w.address
    where w.is_working
      -- nobody else can buy a government name, so only other addresses need their page read
      and (
          ({{ is_government_domain('j.website_url') }} and coalesce({{ is_government_domain('w.final_url') }}, true))
          or coalesce(page.is_working, false)
      )
      and not {{ is_inner_page('j.website_url', 'j.jurisdiction_type') }}
      -- an address that leads to another host has to lead to the same place
      and (
          w.final_url is null
          or split_part({{ bare_url('w.final_url') }}, '/', 1) = split_part(w.address, '/', 1)
          or {{ holds_place_name('w.final_url', 'j.display_name') }}
      )
      -- two places with one name: the address must say which, by its county, and no source may give it to the other
      and not exists (
          select 1 from namesake as n
          where n.jurisdiction_id = j.jurisdiction_id and n.same_type
            and coalesce(strpos(regexp_replace(split_part(w.address, '/', 1), '[^a-z]', '', 'g'), j.county_word), 0) = 0
      )
      and not exists (select 1 from namesake_address as n where n.jurisdiction_id = j.jurisdiction_id and n.address = w.address)
      and not exists (
          select 1 from {{ ref('open_data_left_out') }} as x
          where x.jurisdiction_id = j.jurisdiction_id and x.what = 'website' and {{ bare_url('x.address') }} = w.address
      )
      and not {{ landed_nowhere('w.final_url') }}
      and not {{ is_not_a_government_site('j.website_url') }}
      and not {{ is_one_office_site('j.website_url') }}
      -- nor may it pass the reader on to one
      and not coalesce({{ is_not_a_government_site('w.final_url') }}, false)
      and not coalesce({{ is_one_office_site('w.final_url') }}, false)
      -- one list that anyone can edit, or one link on a state page, isn't enough for an address without the place's name,
      -- unless the page itself names the place
      and (
          a.is_registry or a.source_count > 1 or coalesce(page.is_working, false)
          or {{ holds_place_name('j.website_url', 'j.display_name') }}
      )
      -- a village can have the same name as the town around it, and another government's site is not its own
      and not {{ is_surrounding_town_site('j.website_url', 'j.jurisdiction_type', 'j.display_name', 'j.state_code') }}
      and not coalesce({{ is_surrounding_town_site('w.final_url', 'j.jurisdiction_type', 'j.display_name', 'j.state_code') }}, false)
      -- a school district listed under its town's front page has no site of its own on record
      and not (
          j.jurisdiction_type = 'school_district'
          and exists (
              select 1 from place as town
              where town.jurisdiction_type in ('city', 'town') and town.state_code = j.state_code and town.address = a.address
          )
      )
      -- a county's site is not the site of a city or town in it
      and not (j.jurisdiction_type in ('city', 'town') and j.display_name !~* 'county' and a.address ~ '^[^/]*county')
),

-- two cities or towns of one state can't both own an address. The one with the better claim keeps it; when we can't tell
-- whose it is, neither does
contested_address as materialized (
    select distinct a.jurisdiction_id
    from own_site as a
    inner join own_site as b
        on b.state_code = a.state_code and b.address = a.address and b.jurisdiction_id <> a.jurisdiction_id
    inner join place as me on me.jurisdiction_id = a.jurisdiction_id
    inner join place as them on them.jurisdiction_id = b.jurisdiction_id
    where a.jurisdiction_type in ('city', 'town') and b.jurisdiction_type in ('city', 'town')
      and not {{ has_the_better_claim('a.address', 'me', 'them') }}
),

-- the federal list files Bureau of Indian Education schools under BI, which isn't a state: take the state the school stands in
school_state as (
    select nces_district_id, min(state_code) as state_code, min(state) as state_name
    from {{ ref('public_school') }}
    where state_code <> 'BI' and state is not null
    group by 1
    having count(distinct state_code) = 1
),

linked as (
    select
        j.*,
        case when w.jurisdiction_id is not null then j.website_url end                  as working_website_url,
        w.checked_at                                                                    as website_day,
        agenda.url as agenda_portal_url, agenda.platform, agenda.last_ok_at as agenda_day,
        video.url as video_archive_url, video.last_ok_at as video_day
    from {{ ref('jurisdictions') }} as j
    left join own_site as w
        on w.jurisdiction_id = j.jurisdiction_id
        and not exists (select 1 from contested_address as c where c.jurisdiction_id = w.jurisdiction_id)
    left join latest_source as agenda on agenda.jurisdiction_id = j.jurisdiction_id and not agenda.is_video
    left join latest_source as video on video.jurisdiction_id = j.jurisdiction_id and video.is_video
    where j.geoid is not null
      -- a census-designated place has no government of its own
      and (j.is_government or j.jurisdiction_type in ('state', 'school_district'))
)

select
    l.jurisdiction_id::text                                                             as jurisdiction_id,
    regexp_replace(i.open_states_jurisdiction_id, '^ocd-jurisdiction/(.+)/[^/]+$', 'ocd-division/\1')::text as ocd_id,
    l.geoid::text                                                                       as geoid,
    c.county_geoid::text                                                                as fips,
    coalesce(s.state_code, l.state_code)::text                                          as state_code,
    coalesce(s.state_name, l.state_name)::text                                                                  as state,
    l.display_name::text                                                                as display_name,
    l.jurisdiction_type::text                                                           as jurisdiction_type,
    l.working_website_url::text                                                         as website_url,
    l.agenda_portal_url::text                                                           as agenda_portal_url,
    l.platform::text                                                                    as platform,
    l.video_archive_url::text                                                           as video_archive_url,
    (least(l.website_day, l.agenda_day, l.video_day) at time zone 'UTC')::date          as verified_date
from linked as l
left join school_state as s on l.state_code = 'BI' and s.nces_district_id = l.geoid
left join {{ ref('int_jurisdictions') }} as i on i.jurisdiction_id = l.jurisdiction_id
left join {{ ref('jurisdiction_county') }} as c on c.jurisdiction_id = l.jurisdiction_id
where least(l.website_day, l.agenda_day, l.video_day) is not null
  and (l.state_code <> 'BI' or s.state_code is not null)
