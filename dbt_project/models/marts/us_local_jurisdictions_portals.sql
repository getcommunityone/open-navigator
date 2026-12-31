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

-- the last check of each address itself; one of another address (a neighbour's site, an old one) says nothing about it
address_check as (
    select distinct on (jurisdiction_id, {{ bare_url('url') }})
        jurisdiction_id, {{ bare_url('url') }} as address, checked_at, is_working, final_url
    from {{ ref('stg_jurisdiction_url_check') }}
    where is_checked
    order by jurisdiction_id, {{ bare_url('url') }}, checked_at desc
),

-- addresses we know only from the Texas Municipal League or U.S. Conference of Mayors lists: no license to republish
unlicensed_address as (
    select jurisdiction_id, {{ bare_url('website_url') }} as address
    from {{ ref('int_jurisdiction_websites') }}
    where jurisdiction_id is not null and website_url is not null
    group by 1, 2
    having bool_and(coalesce(website_source = 'uscm' or website_record_key like 'tml|%', false))
),

linked as (
    select
        j.*,
        case when w.jurisdiction_id is not null then j.website_url end                  as working_website_url,
        w.checked_at                                                                    as website_day,
        agenda.url as agenda_portal_url, agenda.platform, agenda.last_ok_at as agenda_day,
        video.url as video_archive_url, video.last_ok_at as video_day
    from {{ ref('jurisdictions') }} as j
    left join address_check as w
        on w.jurisdiction_id = j.jurisdiction_id
        and w.address = {{ bare_url('j.website_url') }}
        and w.is_working
        and not {{ landed_nowhere('w.final_url') }}
        and not {{ is_not_a_government_site('j.website_url') }}
        and not exists (
            select 1 from unlicensed_address as u
            where u.jurisdiction_id = j.jurisdiction_id and u.address = w.address
        )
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
    l.state_code::text                                                                  as state_code,
    l.state_name::text                                                                  as state,
    l.display_name::text                                                                as display_name,
    l.jurisdiction_type::text                                                           as jurisdiction_type,
    l.working_website_url::text                                                         as website_url,
    l.agenda_portal_url::text                                                           as agenda_portal_url,
    l.platform::text                                                                    as platform,
    l.video_archive_url::text                                                           as video_archive_url,
    (least(l.website_day, l.agenda_day, l.video_day) at time zone 'UTC')::date          as verified_date
from linked as l
left join {{ ref('int_jurisdictions') }} as i on i.jurisdiction_id = l.jurisdiction_id
left join {{ ref('jurisdiction_county') }} as c on c.jurisdiction_id = l.jurisdiction_id
where least(l.website_day, l.agenda_day, l.video_day) is not null
