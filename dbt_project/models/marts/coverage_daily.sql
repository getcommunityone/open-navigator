{{
    config(
        materialized='incremental',
        unique_key=['report_date', 'state_code', 'jurisdiction_kind', 'measure'],
        incremental_strategy='delete+insert',
        on_schema_change='fail',
        contract={'enforced': true},
        tags=['marts', 'ops_report']
    )
}}

/*
    gold.coverage_daily: how complete our record is, one snapshot a day (#4445).

    GRAIN: one row per report_date, state_code, jurisdiction_kind and measure.
    PK   : (report_date, state_code, jurisdiction_kind, measure).

    state_code is 'US' for the national row. jurisdiction_kind is city, town, county, school_district or special_district (or 'state' for the count of states in our list), and
    'all' for a crawl total of the last 24 hours. value is how many governments have the thing (or how many rows the
    crawl added), and NULL when we cannot read it: never 0 for "unknown". source names the table it came from.

    A government is a row of jurisdictions with is_government (a school district, a state and a place that is not a
    government are left out). Its kind comes from jurisdiction_type.

    Each run adds today's snapshot. A second run on the same day replaces that day's rows (delete+insert on the key), and
    earlier days are never touched, so the change since yesterday is a subtraction of two stored days. Never build this
    with a full refresh: that would drop the history. It is an internal report table, so it stays in gold and is not
    published to public.
*/

with governments_kind as (
    select
        jurisdiction_id,
        state_code::text as state_code,
        case jurisdiction_category
            when 'county' then 'county'
            when 'municipality' then 'city'
            when 'township' then 'town'
            when 'school_district' then 'school_district'
        end as jurisdiction_kind,
        nullif(trim(website_url), '') as website_url,
        population::bigint as population   -- NULL when unknown (townships have none loaded): never read as 0 people
    from {{ ref('jurisdictions') }}
    where is_government
      and state_code is not null
      and jurisdiction_category in ('county', 'municipality', 'township', 'school_district')
    union all
    -- special districts are not in jurisdictions: each one is a Census of Governments unit, so each is a government
    select
        jurisdiction_id,
        state_code::text,
        'special_district',
        nullif(trim(website_url), ''),
        null::bigint   -- special districts have no population
    from {{ ref('special_districts') }}
    where state_code is not null
),

-- every government that has a meeting on record, with the meeting's date
meeting as (
    select jurisdiction_id, meeting_date from {{ ref('meeting_source_map') }}
    union all
    select jurisdiction_id, meeting_date from {{ ref('platform_meeting') }}
),

-- one set of government ids per measure
website as (
    select jurisdiction_id from governments_kind where website_url is not null
),
meeting_page as (
    select distinct jurisdiction_id from {{ ref('jurisdiction_meeting_source') }}
),
youtube_channel as (
    select distinct c.j ->> 'jurisdiction_id' as jurisdiction_id
    from {{ source('bronze', 'bronze_events_channels') }} as ch
    cross join lateral jsonb_array_elements(
        case when jsonb_typeof(ch.jurisdictions) = 'array' then ch.jurisdictions else '[]'::jsonb end
    ) as c(j)
    where not coalesce(ch.flagged_as_junk, false)
),
video as (
    select distinct jurisdiction_id from {{ ref('meeting_video_jurisdiction') }}
),
transcript as (
    select distinct jurisdiction_id from {{ ref('meeting_source_map') }} where is_recorded
),
any_meeting as (
    select distinct jurisdiction_id from meeting where jurisdiction_id is not null
    union
    select jurisdiction_id from video
),
recent_meeting as (
    select distinct jurisdiction_id from meeting
    where meeting_date between current_date - 30 and current_date
),
upcoming as (
    -- only the meeting platforms list meetings ahead of today; a date past a year out is a typo, not a meeting
    select distinct jurisdiction_id from {{ ref('platform_meeting') }}
    where meeting_date between current_date and current_date + 366
),
officials as (
    select distinct jurisdiction_id from {{ ref('person_government') }} where is_current
),
local_events as (
    select distinct jurisdiction_id from {{ ref('city_event') }} where on_calendar
),

-- ids a source holds at all, whatever their kind: they say whether a source can carry school and special districts
platform_ids as (
    select distinct jurisdiction_id from {{ ref('platform_meeting') }}
),
officials_ids as (
    select distinct jurisdiction_id from {{ ref('person_government') }}
),
events_ids as (
    select distinct jurisdiction_id from {{ ref('city_event') }}
),

-- a source with no rows at all is unavailable, not a count of zero
available as (
    select
        (select count(*) > 0 from {{ ref('jurisdictions') }}) as governments,
        (select count(*) > 0 from governments_kind where website_url is not null) as website,
        (select count(*) > 0 from {{ ref('jurisdiction_meeting_source') }}) as meeting_page,
        (select count(*) > 0 from youtube_channel) as youtube_channel,
        (select count(*) > 0 from {{ ref('meeting_video_jurisdiction') }}) as video,
        (select count(*) > 0 from transcript) as transcript,
        (select count(*) > 0 from meeting) as meeting,
        (select count(*) > 0 from platform_ids) as platform,
        (select count(*) > 0 from officials_ids) as officials,
        (select count(*) > 0 from events_ids) as local_events
),

flags as (
    select
        g.state_code,
        g.jurisdiction_kind,
        g.population,
        w.jurisdiction_id is not null as has_website,
        mp.jurisdiction_id is not null as has_meeting_page,
        yc.jurisdiction_id is not null as has_youtube_channel,
        v.jurisdiction_id is not null as has_video,
        t.jurisdiction_id is not null as has_transcript,
        am.jurisdiction_id is not null as has_any_meeting,
        rm.jurisdiction_id is not null as has_recent_meeting,
        up.jurisdiction_id is not null as has_upcoming_meeting,
        o.jurisdiction_id is not null as has_officials,
        le.jurisdiction_id is not null as has_local_events,
        -- is the government in the source at all (whatever the source says about it)
        pi.jurisdiction_id is not null as in_platform,
        oi.jurisdiction_id is not null as in_officials,
        ei.jurisdiction_id is not null as in_events
    from governments_kind as g
    left join website as w using (jurisdiction_id)
    left join meeting_page as mp using (jurisdiction_id)
    left join youtube_channel as yc using (jurisdiction_id)
    left join video as v using (jurisdiction_id)
    left join transcript as t using (jurisdiction_id)
    left join any_meeting as am using (jurisdiction_id)
    left join recent_meeting as rm using (jurisdiction_id)
    left join upcoming as up using (jurisdiction_id)
    left join officials as o using (jurisdiction_id)
    left join local_events as le using (jurisdiction_id)
    left join platform_ids as pi using (jurisdiction_id)
    left join officials_ids as oi using (jurisdiction_id)
    left join events_ids as ei using (jurisdiction_id)
),

-- Can a source carry this kind? School and special districts are only counted for a measure when the source holds at
-- least one government of that kind; otherwise we never looked, and the figure is unavailable, not 0.
presence as (
    select
        jurisdiction_kind,
        bool_or(has_meeting_page) as meeting_page,
        bool_or(has_youtube_channel) as youtube_channel,
        bool_or(has_video) as video,
        bool_or(has_transcript) as transcript,
        bool_or(has_any_meeting) as meeting,
        bool_or(in_platform) as platform,
        bool_or(in_officials) as officials,
        bool_or(in_events) as local_events
    from flags
    group by jurisdiction_kind
),

-- each state and kind, then the nation (state_code 'US')
grouped as (
    select
        coalesce(state_code, 'US') as state_code,
        jurisdiction_kind,
        count(*) as governments,
        count(*) filter (where has_website) as with_website,
        count(*) filter (where has_meeting_page) as with_meeting_page,
        count(*) filter (where has_youtube_channel) as with_youtube_channel,
        count(*) filter (where has_video) as with_video,
        count(*) filter (where has_transcript) as with_transcript,
        count(*) filter (where has_any_meeting) as any_meeting_on_record,
        count(*) filter (where has_recent_meeting) as meeting_last_30_days,
        count(*) filter (where has_upcoming_meeting) as upcoming_meeting,
        count(*) filter (where has_officials) as with_officials,
        count(*) filter (where has_local_events) as with_local_events,
        -- people living in a government of the kind that has the thing; NULL when no population is known
        sum(population) as governments_pop,
        case when sum(population) is null then null
            else coalesce(sum(population) filter (where has_website), 0) end as with_website_pop,
        case when sum(population) is null then null
            else coalesce(sum(population) filter (where has_meeting_page), 0) end as with_meeting_page_pop,
        case when sum(population) is null then null
            else coalesce(sum(population) filter (where has_youtube_channel), 0) end as with_youtube_channel_pop,
        case when sum(population) is null then null
            else coalesce(sum(population) filter (where has_video), 0) end as with_video_pop,
        case when sum(population) is null then null
            else coalesce(sum(population) filter (where has_transcript), 0) end as with_transcript_pop,
        case when sum(population) is null then null
            else coalesce(sum(population) filter (where has_any_meeting), 0) end as any_meeting_on_record_pop,
        case when sum(population) is null then null
            else coalesce(sum(population) filter (where has_recent_meeting), 0) end as meeting_last_30_days_pop,
        case when sum(population) is null then null
            else coalesce(sum(population) filter (where has_upcoming_meeting), 0) end as upcoming_meeting_pop,
        case when sum(population) is null then null
            else coalesce(sum(population) filter (where has_officials), 0) end as with_officials_pop,
        case when sum(population) is null then null
            else coalesce(sum(population) filter (where has_local_events), 0) end as with_local_events_pop
    from flags
    group by grouping sets ((state_code, jurisdiction_kind), (jurisdiction_kind))
),

government_rows as (
    select
        g.state_code,
        g.jurisdiction_kind,
        m.measure,
        case when m.is_available then m.value end as value,
        case when m.is_available and m.value is not null then m.source else 'not available' end as source
    from grouped as g
    cross join available as a
    join presence as p using (jurisdiction_kind)
    cross join lateral (
        values
            ('governments', g.governments, a.governments, 'jurisdictions (is_government), special_districts'),
            ('with_website', g.with_website, a.website, 'jurisdictions.website_url, special_districts.website_url'),
            ('with_meeting_page', g.with_meeting_page,
                a.meeting_page and (g.jurisdiction_kind in ('county', 'city', 'town') or p.meeting_page),
                'jurisdiction_meeting_source'),
            ('with_youtube_channel', g.with_youtube_channel,
                a.youtube_channel and (g.jurisdiction_kind in ('county', 'city', 'town') or p.youtube_channel),
                'bronze_events_channels (not flagged as junk)'),
            ('with_video', g.with_video,
                a.video and (g.jurisdiction_kind in ('county', 'city', 'town') or p.video),
                'meeting_video_jurisdiction'),
            ('with_transcript', g.with_transcript,
                a.transcript and (g.jurisdiction_kind in ('county', 'city', 'town') or p.transcript),
                'meeting_source_map (is_recorded)'),
            ('any_meeting_on_record', g.any_meeting_on_record,
                a.meeting and a.platform and (g.jurisdiction_kind in ('county', 'city', 'town') or p.meeting),
                'meeting_source_map, platform_meeting, meeting_video_jurisdiction'),
            ('meeting_last_30_days', g.meeting_last_30_days,
                a.meeting and a.platform and (g.jurisdiction_kind in ('county', 'city', 'town') or p.meeting),
                'meeting_source_map, platform_meeting'),
            ('upcoming_meeting', g.upcoming_meeting,
                a.platform and (g.jurisdiction_kind in ('county', 'city', 'town') or p.platform),
                'platform_meeting'),
            ('with_officials', g.with_officials,
                a.officials and (g.jurisdiction_kind in ('county', 'city', 'town') or p.officials),
                'person_government (is_current)'),
            ('with_local_events', g.with_local_events,
                a.local_events and (g.jurisdiction_kind in ('county', 'city', 'town') or p.local_events),
                'city_event (on_calendar)'),
            ('governments_pop', g.governments_pop, a.governments, 'jurisdictions.population (is_government)'),
            ('with_website_pop', g.with_website_pop, a.website, 'jurisdictions.website_url, special_districts.website_url'),
            ('with_meeting_page_pop', g.with_meeting_page_pop,
                a.meeting_page and (g.jurisdiction_kind in ('county', 'city', 'town') or p.meeting_page),
                'jurisdiction_meeting_source'),
            ('with_youtube_channel_pop', g.with_youtube_channel_pop,
                a.youtube_channel and (g.jurisdiction_kind in ('county', 'city', 'town') or p.youtube_channel),
                'bronze_events_channels (not flagged as junk)'),
            ('with_video_pop', g.with_video_pop,
                a.video and (g.jurisdiction_kind in ('county', 'city', 'town') or p.video),
                'meeting_video_jurisdiction'),
            ('with_transcript_pop', g.with_transcript_pop,
                a.transcript and (g.jurisdiction_kind in ('county', 'city', 'town') or p.transcript),
                'meeting_source_map (is_recorded)'),
            ('any_meeting_on_record_pop', g.any_meeting_on_record_pop,
                a.meeting and a.platform and (g.jurisdiction_kind in ('county', 'city', 'town') or p.meeting),
                'meeting_source_map, platform_meeting, meeting_video_jurisdiction'),
            ('meeting_last_30_days_pop', g.meeting_last_30_days_pop,
                a.meeting and a.platform and (g.jurisdiction_kind in ('county', 'city', 'town') or p.meeting),
                'meeting_source_map, platform_meeting'),
            ('upcoming_meeting_pop', g.upcoming_meeting_pop,
                a.platform and (g.jurisdiction_kind in ('county', 'city', 'town') or p.platform),
                'platform_meeting'),
            ('with_officials_pop', g.with_officials_pop,
                a.officials and (g.jurisdiction_kind in ('county', 'city', 'town') or p.officials),
                'person_government (is_current)'),
            ('with_local_events_pop', g.with_local_events_pop,
                a.local_events and (g.jurisdiction_kind in ('county', 'city', 'town') or p.local_events),
                'city_event (on_calendar)')
    ) as m(measure, value, is_available, source)
),

-- Accounted for: every Census of Governments 2022 unit and every row of our list lands in one bucket.
census as (
    select
        census_gov_id,
        -- a few units lack a state code: take it from the state's FIPS code
        coalesce(state_code, (select j.state_code from {{ ref('jurisdictions') }} as j
            where j.jurisdiction_category = 'state' and j.geoid = fips_state))::text as state_code,
        case
            when sheet = 'general_purpose' and unit_type like '1%' then 'county'
            when sheet = 'general_purpose' and unit_type like '2%' then 'city'
            when sheet = 'general_purpose' and unit_type like '3%' then 'town'
            when sheet = 'school_district' then 'school_district'
            when sheet = 'special_district' then 'special_district'
        end as jurisdiction_kind,
        fips_state, fips_county, fips_place
    from {{ source('bronze', 'bronze_census_government_unit') }}
    where is_active and source_year = 2022   -- dependent school districts are not separate governments
),
census_kind as (
    select * from census where jurisdiction_kind is not null and state_code is not null
),
census_matched as (
    -- the Census unit's FIPS codes name our row: county = state+county, city = state+place, town = state+county+subdivision
    select c.census_gov_id, c.state_code, c.jurisdiction_kind
    from census_kind as c
    join {{ ref('jurisdictions') }} as j
        on j.is_government
        and (
            (c.jurisdiction_kind = 'county' and j.jurisdiction_category = 'county'
                and j.geoid = c.fips_state || c.fips_county)
            or (c.jurisdiction_kind = 'city' and j.jurisdiction_category = 'municipality'
                and j.geoid = c.fips_state || c.fips_place)
            or (c.jurisdiction_kind = 'town' and j.jurisdiction_category = 'township'
                and j.geoid = c.fips_state || c.fips_county || c.fips_place)
        )
    union
    select c.census_gov_id, c.state_code, c.jurisdiction_kind
    from census_kind as c
    join {{ ref('special_districts') }} as s on s.census_gov_id = c.census_gov_id
    where c.jurisdiction_kind = 'special_district'
),
not_government as (
    select
        state_code::text as state_code,
        case jurisdiction_category
            when 'county' then 'county'
            when 'municipality' then 'city'
            when 'township' then 'town'
            when 'school_district' then 'school_district'
        end as jurisdiction_kind,
        count(*) as n
    from {{ ref('jurisdictions') }}
    where not is_government and state_code is not null
    group by 1, 2
),
account_grid as (
    select s.state_code, k.jurisdiction_kind
    from (
        select state_code from census_kind
        union select state_code from governments_kind
        union select state_code::text from {{ ref('jurisdictions') }} where state_code is not null
    ) as s
    cross join (
        values ('county'), ('city'), ('town'), ('school_district'), ('special_district')
    ) as k(jurisdiction_kind)
),
account_counts as (
    select
        a.state_code,
        a.jurisdiction_kind,
        (select count(*) from census_kind c
            where c.state_code = a.state_code and c.jurisdiction_kind = a.jurisdiction_kind) as census_governments,
        (select count(*) from governments_kind g
            where g.state_code = a.state_code and g.jurisdiction_kind = a.jurisdiction_kind) as in_our_list,
        (select count(*) from census_matched m
            where m.state_code = a.state_code and m.jurisdiction_kind = a.jurisdiction_kind) as matched_to_census,
        coalesce((select n from not_government ng
            where ng.state_code = a.state_code and ng.jurisdiction_kind = a.jurisdiction_kind), 0) as not_governments
    from account_grid as a
),
account_grouped as (
    select
        coalesce(state_code, 'US') as state_code,
        jurisdiction_kind,
        sum(census_governments)::bigint as census_governments,
        sum(in_our_list)::bigint as in_our_list,
        sum(matched_to_census)::bigint as matched_to_census,
        sum(not_governments)::bigint as not_governments
    from account_counts
    group by grouping sets ((state_code, jurisdiction_kind), (jurisdiction_kind))
),
account_rows as (
    select
        g.state_code,
        g.jurisdiction_kind,
        m.measure,
        case when m.is_available then m.value end as value,
        case when m.is_available then m.source else 'not available' end as source
    from account_grouped as g
    cross join (select count(*) > 0 as has_census from census_kind) as c
    cross join lateral (
        values
            ('census_governments', g.census_governments, c.has_census,
                'bronze_census_government_unit (2022, active, without dependent school districts)'),
            ('in_our_list', g.in_our_list, true, 'jurisdictions (is_government), special_districts'),
            -- school districts carry no Census id or FIPS code in our list, so they cannot be matched
            ('matched_to_census', g.matched_to_census, c.has_census and g.jurisdiction_kind <> 'school_district',
                'census FIPS codes against jurisdictions.geoid; special_districts.census_gov_id'),
            -- every special district is a Census unit, so none is a non-government
            ('not_governments', g.not_governments, true,
                'jurisdictions (is_government = false): census places, inactive townships, counties with no government')
    ) as m(measure, value, is_available, source)
    union all
    -- the 52 states are in our list and outside the Census of Governments
    select state_code::text, 'state', 'in_our_list', count(*), 'jurisdictions (state)'
    from {{ ref('jurisdictions') }} where jurisdiction_category = 'state' and is_government and state_code is not null
    group by state_code
    union all
    select 'US', 'state', 'in_our_list', count(*), 'jurisdictions (state)'
    from {{ ref('jurisdictions') }} where jurisdiction_category = 'state' and is_government and state_code is not null
),

-- rows each crawl added in the last 24 hours, for the whole country
crawl_rows as (
    select 'US'::text as state_code, 'all'::text as jurisdiction_kind, measure, value::bigint as value, source
    from (
        values
            ('youtube_videos_added_24h',
                (select count(*) from {{ source('bronze', 'bronze_event_youtube') }}
                 where loaded_at >= now() - interval '24 hours'),
                'bronze_event_youtube (loaded_at)'),
            ('platform_meetings_added_24h',
                (select count(*) from {{ source('bronze', 'bronze_platform_meeting') }}
                 where first_seen_at >= now() - interval '24 hours'),
                'bronze_platform_meeting (first_seen_at)'),
            ('openpublica_meetings_added_24h',
                (select count(*) from {{ source('bronze', 'bronze_openpublica_meeting') }}
                 where ingestion_date >= now() - interval '24 hours'),
                'bronze_openpublica_meeting (ingestion_date)'),
            ('meeting_pages_surveyed_24h',
                (select count(*) from {{ source('bronze', 'bronze_jurisdiction_meeting_source') }}
                 where surveyed_at >= now() - interval '24 hours'),
                'bronze_jurisdiction_meeting_source (surveyed_at)')
    ) as c(measure, value, source)
)

select
    current_date as report_date,
    state_code::text as state_code,
    jurisdiction_kind::text as jurisdiction_kind,
    measure::text as measure,
    value::integer as value,
    source::text as source
from (
    select * from government_rows
    union all
    select state_code, jurisdiction_kind, measure, value, source from account_rows
    union all
    select * from crawl_rows
) as rows
