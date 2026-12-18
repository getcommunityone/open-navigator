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

    state_code is 'US' for the national row. jurisdiction_kind is city, town or county for a measure of governments, and
    'all' for a crawl total of the last 24 hours. value is how many governments have the thing (or how many rows the
    crawl added), and NULL when we cannot read it: never 0 for "unknown". source names the table it came from.

    A government is a row of jurisdictions with is_government (a school district, a state and a place that is not a
    government are left out). Its kind comes from jurisdiction_type.

    Each run adds today's snapshot. A second run on the same day replaces that day's rows (delete+insert on the key), and
    earlier days are never touched, so the change since yesterday is a subtraction of two stored days. Never build this
    with a full refresh: that would drop the history. It is an internal report table, so it stays in gold and is not
    published to public.
*/

with governments as (
    select
        jurisdiction_id,
        state_code::text as state_code,
        case
            when jurisdiction_type ilike '%county%' then 'county'
            when jurisdiction_type ilike '%town%' then 'town'
            when jurisdiction_type ilike '%city%' then 'city'
        end as jurisdiction_kind,
        nullif(trim(website_url), '') as website_url
    from {{ ref('jurisdictions') }}
    where is_government
      and state_code is not null
),

governments_kind as (
    select * from governments where jurisdiction_kind is not null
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
        (select count(*) > 0 from {{ ref('platform_meeting') }}) as platform,
        (select count(*) > 0 from {{ ref('person_government') }}) as officials,
        (select count(*) > 0 from {{ ref('city_event') }}) as local_events
),

flags as (
    select
        g.state_code,
        g.jurisdiction_kind,
        true as has_government,
        w.jurisdiction_id is not null as has_website,
        mp.jurisdiction_id is not null as has_meeting_page,
        yc.jurisdiction_id is not null as has_youtube_channel,
        v.jurisdiction_id is not null as has_video,
        t.jurisdiction_id is not null as has_transcript,
        am.jurisdiction_id is not null as has_any_meeting,
        rm.jurisdiction_id is not null as has_recent_meeting,
        up.jurisdiction_id is not null as has_upcoming_meeting,
        o.jurisdiction_id is not null as has_officials,
        le.jurisdiction_id is not null as has_local_events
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
        count(*) filter (where has_local_events) as with_local_events
    from flags
    group by grouping sets ((state_code, jurisdiction_kind), (jurisdiction_kind))
),

government_rows as (
    select
        g.state_code,
        g.jurisdiction_kind,
        m.measure,
        case when m.is_available then m.value end as value,
        case when m.is_available then m.source else 'not available' end as source
    from grouped as g
    cross join available as a
    cross join lateral (
        values
            ('governments', g.governments, a.governments, 'jurisdictions (is_government)'),
            ('with_website', g.with_website, a.website, 'jurisdictions.website_url'),
            ('with_meeting_page', g.with_meeting_page, a.meeting_page, 'jurisdiction_meeting_source'),
            ('with_youtube_channel', g.with_youtube_channel, a.youtube_channel,
                'bronze_events_channels (not flagged as junk)'),
            ('with_video', g.with_video, a.video, 'meeting_video_jurisdiction'),
            ('with_transcript', g.with_transcript, a.transcript, 'meeting_source_map (is_recorded)'),
            ('any_meeting_on_record', g.any_meeting_on_record, a.meeting and a.platform,
                'meeting_source_map, platform_meeting, meeting_video_jurisdiction'),
            ('meeting_last_30_days', g.meeting_last_30_days, a.meeting and a.platform,
                'meeting_source_map, platform_meeting'),
            ('upcoming_meeting', g.upcoming_meeting, a.platform, 'platform_meeting'),
            ('with_officials', g.with_officials, a.officials, 'person_government (is_current)'),
            ('with_local_events', g.with_local_events, a.local_events, 'city_event (on_calendar)')
    ) as m(measure, value, is_available, source)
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
    select * from crawl_rows
) as rows
