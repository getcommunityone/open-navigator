{{ config(materialized='table', tags=['marts', 'short_term_rentals']) }}

/*
    Short-term rental (STR) host and owner alliances and associations (#2204), from our own nonprofit master
    (mdm_organization), not from a third-party list. Gold only: nothing here is in the public serving list.

    GRAIN: one row per master_org_id that is an STR alliance or association.

    SELECTION: a name pattern (short-term rental, vacation rental, vacation home, STR alliance/association, home
    sharing), minus the hand-reviewed false matches in the str_alliance_exclusion seed. The pattern is deliberately
    wide and the seed narrows it: senior home-sharing programs, single rental LLCs and name fragments (STR = Street)
    all match the pattern and are excluded one by one with a reason. A new match that nobody reviewed would be a row
    here, so review the diff of this table when the pattern or the master changes.

    SCOPE, from the name: national (the Vacation Rental Management Association), regional (a named region or
    island), county ("County" in the name), state (a state name or its NC/NH abbreviation), otherwise local.

    JURISDICTION (nullable): state scope -> the state jurisdiction of the org's state; county scope -> the county
    jurisdiction of that state whose name is in the org's name (Chelan County, not the county of the mailing ZIP);
    local scope -> the org's dominant city in mdm_bridge_org_jurisdiction. Regional and national bodies have no one
    jurisdiction, so theirs is null (never guessed).

    STR MEETINGS: str_meeting_count and str_latest_meeting_date count the distinct recorded meetings in
    topic_transcript_link for topic 100003 (Short-term rentals) attached to that jurisdiction
    (meeting_video_jurisdiction). Null jurisdiction -> 0 and null date.

    PK : master_org_id
    FK : master_org_id -> mdm_organization, jurisdiction_id -> jurisdictions
*/

with org as (
    select
        master_org_id,
        org_name,
        ein,
        initcap(city_norm) as city,
        state_code,
        nullif(btrim(website), '') as website_url
    from {{ ref('mdm_organization') }}
    where org_name ~* '(short[- ]?term[- ]rental|vacation[- ]rental|vacation[- ]home|home[- ]?shar|\mstr\M[ -](alliance|association))'
      and master_org_id not in (select master_org_id from {{ ref('str_alliance_exclusion') }})
),

state as (
    select state_code, name as state, jurisdiction_id as state_jurisdiction_id
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'state'
),

scoped as (
    select
        o.*,
        case
            when o.org_name ~* '^vacation rental management association$' then 'national'
            when o.org_name ~* '(big island|poconos|south florida|northern ohio|lake tahoe|valley|sanibel and captiva|maui)' then 'regional'
            when o.org_name ~* '\mcounty\M' then 'county'
            when o.org_name ~* '^(nc|nh) ' or o.org_name ~* '(alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|new york|north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|south dakota|tennessee|texas|utah|vermont|virginia(?! beach)|washington|west virginia|wisconsin|wyoming|puerto rico)'
                 then 'state'
            else 'local'
        end as scope
    from org as o
),

-- "Mt Washington Valley" is a region and "Virginia Beach" a city, so regional is tested before state above;
-- a state-scope row whose name only mentions a state as a place inside another word is caught in review (seed).

county_match as (
    select distinct on (s.master_org_id) s.master_org_id, j.jurisdiction_id
    from scoped as s
    join {{ ref('jurisdictions') }} as j
      on j.jurisdiction_type = 'county'
     and j.state_code = s.state_code
     and lower(s.org_name) like '%' || lower(j.name) || '%'
    where s.scope = 'county'
    order by s.master_org_id, length(j.name) desc
),

-- A city named in the org's name wins (Palm Desert, Middletown), because city_norm is a mailing city and is
-- sometimes abbreviated or elsewhere. Without a named city, the org's dominant city in the bridge.
city_named as (
    select distinct on (s.master_org_id) s.master_org_id, j.jurisdiction_id
    from scoped as s
    join {{ ref('jurisdictions') }} as j
      on j.jurisdiction_type = 'city'
     and j.state_code = s.state_code
     and (
          ' ' || lower(s.org_name) || ' ' like '% ' || lower(j.name) || ' %'
          -- Consolidated city-counties are named "Nashville-Davidson metropolitan government (balance)",
          -- "Indianapolis city (balance)": match on the leading city name.
          or (j.name ~* '\(balance\)$'
              and ' ' || lower(s.org_name) || ' ' like '% '
                  || substring(lower(j.name) from '^([a-z .'']+?)(?:-|/| city| county| unified| metropolitan| consolidated| \()')
                  || ' %')
         )
    where s.scope = 'local'
    order by s.master_org_id, length(j.name) desc, j.population desc nulls last
),

city_match as (
    select s.master_org_id, coalesce(n.jurisdiction_id, b.jurisdiction_id) as jurisdiction_id
    from scoped as s
    left join city_named as n on n.master_org_id = s.master_org_id
    left join {{ ref('mdm_bridge_org_jurisdiction') }} as b
      on b.master_org_id = s.master_org_id and b.jurisdiction_level = 'city' and b.is_dominant
    where s.scope = 'local'
),

linked as (
    select
        s.*,
        case s.scope
            when 'state'  then st.state_jurisdiction_id
            when 'county' then cm.jurisdiction_id
            when 'local'  then ci.jurisdiction_id
        end as jurisdiction_id
    from scoped as s
    left join state        as st on st.state_code = s.state_code
    left join county_match as cm on cm.master_org_id = s.master_org_id
    left join city_match   as ci on ci.master_org_id = s.master_org_id
),

meetings as (
    select
        v.jurisdiction_id,
        count(distinct l.video_id)::integer as n_meetings,
        max(l.event_date)                   as latest_date
    from {{ ref('topic_transcript_link') }} as l
    join {{ ref('meeting_video_jurisdiction') }} as v on v.video_id = l.video_id
    where l.topic_id = 100003
    group by v.jurisdiction_id
)

select
    l.master_org_id::text                         as master_org_id,
    l.scope::text                                 as scope,
    l.org_name::text                              as name,
    l.ein::text                                   as ein,
    l.city::text                                  as city,
    l.state_code::text                            as state_code,
    st.state::text                                as state,
    l.website_url::text                           as website_url,
    l.jurisdiction_id::text                       as jurisdiction_id,
    coalesce(m.n_meetings, 0)::integer            as str_meeting_count,
    m.latest_date::date                           as str_latest_meeting_date
from linked as l
left join state    as st on st.state_code = l.state_code
left join meetings as m  on m.jurisdiction_id = l.jurisdiction_id
