/*
    gold.meeting_metadata_check (#3345): does what was said in a meeting fit the place and date we file it under?
    One row per read meeting, (video_id, prompt_version), as in meeting_reading. A check and a review list: no page
    shows it, and it moves nothing. A wrong filing is fixed by a reviewed row in youtube_channel_attribution_override.

    place_check, first that fits:
      not_placed    we file the meeting under no government, so there is nothing to compare.
      differs       the body heard is another kind of government: "Florence City Council" filed under Lauderdale County,
                    "York County Council" filed under the city of York.
      agrees        the body or place heard names the government on file.
      not_heard     no place was heard.
      agrees        the place is a city or town in the county on file ("Crawfordsville" for Montgomery County, IN), or
                    the county that holds the city on file.
      not_a_place   a room or building ("Council Chambers").
      differs       anything else: another place, or a name misheard ("Coleman County" for Cullman).
    date_check: agrees within 1 day of the date on file; not_heard when either date is missing. Reads before pass2-v5
    were not asked for the date.

    PK : (video_id, prompt_version), FK -> meeting_reading
    FK : jurisdiction_id -> jurisdictions
*/

with reading as (
    select
        r.video_id, r.prompt_version, r.video_url, r.jurisdiction_id, r.state_code, r.state, r.place_heard, r.body_heard,
        p.date_heard,
        coalesce(y.event_date, o.meeting_date::date, m.meeting_date::date) as event_date
    from {{ ref('meeting_reading') }} as r
    left join {{ ref('stg_meeting_pass2') }} as p
        on p.video_id = r.video_id and p.prompt_version = r.prompt_version and p.is_latest_passed
    left join (
        select video_id, min(event_date)::date as event_date
        from {{ ref('event_youtube_with_jurisdiction') }}
        where video_id in (select video_id from {{ ref('meeting_reading') }})
        group by video_id
    ) as y on y.video_id = r.video_id
    left join {{ ref('meeting_openpublica') }} as o on 'openpublica:' || o.meeting_id = r.video_id
    left join {{ ref('stg_manual_recording') }} as m on m.recording_id = r.video_id
),

named as (
    select
        r.*,
        j.jurisdiction_type,
        lower(j.name) as filed_name,
        -- names compared as letters and digits only, so "Fair Hope" is Fairhope
        regexp_replace(regexp_replace(lower(j.name), ' (county|parish|town|charter|township)$', ''), '[^a-z0-9]', '', 'g') as filed_key,
        regexp_replace(lower(concat_ws(' ', r.body_heard, r.place_heard)), '[^a-z0-9]', '', 'g') as heard_key,
        regexp_replace(regexp_replace(lower(split_part(r.place_heard, ',', 1)), '^(the )?(city|town|village|county) of ', ''),
                       '[^a-z0-9]', '', 'g') as place_key,
        coalesce(r.body_heard ~* '\m(county|parish)\M', false) as body_is_county,
        coalesce(r.body_heard ~* '\m(city|town|village|borough) (council|commission)\M|\malderm[ae]n\M', false) as body_is_city
    from reading as r
    left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = r.jurisdiction_id
),

-- the places whose name is a fair answer to "where are we?": the towns in the county on file, or the city's county
near as (
    select distinct n.video_id, n.prompt_version
    from named as n
    join {{ ref('place_county') }} as pc
        on n.jurisdiction_id in (pc.county_jurisdiction_id, pc.jurisdiction_id)
    join {{ ref('jurisdictions') }} as other
        on other.jurisdiction_id = case when pc.county_jurisdiction_id = n.jurisdiction_id then pc.jurisdiction_id
                                        else pc.county_jurisdiction_id end
    where n.place_key = regexp_replace(lower(other.name), '[^a-z0-9]', '', 'g')
)

select
    n.video_id::text                                                       as video_id,
    n.prompt_version::text                                                 as prompt_version,
    n.jurisdiction_id::text                                                as jurisdiction_id,
    n.state_code::text                                                     as state_code,
    n.state::text                                                          as state,
    n.place_heard::text                                                    as place_heard,
    n.body_heard::text                                                     as body_heard,
    (case
        when n.jurisdiction_id is null then 'not_placed'
        when n.jurisdiction_type = 'county' and n.body_is_city and not n.body_is_county then 'differs'
        when n.jurisdiction_type in ('city', 'town') and n.body_is_county and not n.body_is_city
             and n.filed_name !~ '\mcounty\M' then 'differs'
        when n.filed_key <> '' and position(n.filed_key in n.heard_key) > 0 then 'agrees'
        when n.place_heard is null then 'not_heard'
        when near.video_id is not null then 'agrees'
        when n.place_heard ~* '\m(chambers?|hall|room|boardroom|center|centre|building|courthouse|library|auditorium|school|church|chapel|theat(er|re)|plaza|annex)\M'
            then 'not_a_place'
        else 'differs'
    end)::text                                                             as place_check,
    n.event_date::date                                                     as event_date,
    n.date_heard::date                                                     as date_heard,
    (case
        when n.event_date is null or n.date_heard is null then 'not_heard'
        when abs(n.event_date - n.date_heard) <= 1 then 'agrees'
        else 'differs'
    end)::text                                                             as date_check,
    n.video_url::text                                                      as video_url
from named as n
left join near on near.video_id = n.video_id and near.prompt_version = n.prompt_version
