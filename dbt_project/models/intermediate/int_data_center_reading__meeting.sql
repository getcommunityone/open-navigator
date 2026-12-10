{{ config(materialized='table', tags=['intermediate', 'data_centers', 'unit_readings'],
          indexes=[{'columns': ['video_id'], 'unique': true}]) }}

/*
    int_data_center_reading__meeting (#3006): every meeting considered for data center unit readings, with the two
    facts the marts need about it. Grain: one row per meeting (video_id; an Open Publica meeting is
    'openpublica:<meeting_id>').

    1. Did data centers come up? (discussion) From Jev's on-topic answer over the meeting's units:
         confirmed         at least one unit is about data center facilities at 0.8 or more
         not_data_centers  every unit is at 0.2 or less (a server room, "Windows Server Datacenter", a records centre)
         unclear           anything between: left out of the counts, never guessed
       Null for a meeting the builder held back (status <> 'read').

    2. Where does it count? (jurisdiction_id, county_geoid) Never guessed:
         jurisdiction_id  the source's id, when its type agrees with the name ("... County" is a county)
         exact_name       no id, and the name is exactly one drawable government of the state
       and it stays unplaced (unplaced_reason) when the name and the id disagree, when no government or several match,
       when most of the YouTube channel's recordings belong to another place (a county commission's recording filed
       under a town), or when the government has no county (a school district, a place the crosswalk lacks).
       A county is its own county; a city or town takes jurisdiction_county_crosswalk's, as the topic map does (#2916).
*/

with meeting as (
    select * from {{ ref('stg_meeting_reading__meeting') }} where topic_slug = 'data-centers'
),

unit_topic as (
    select
        u.video_id,
        count(*)::integer                as units,
        count(r.video_id)::integer       as units_read,
        max(r.on_topic_p)                as max_on_topic_p
    from {{ ref('stg_meeting_reading__unit') }} as u
    left join {{ ref('stg_jev__meeting_unit_reading') }} as r
        on r.video_id = u.video_id and r.start_key = u.start_key and r.sent_text_sha256 = u.sent_text_sha256
    where u.topic_slug = 'data-centers' and not u.possible_minor
    group by u.video_id
),

drawable as (
    select
        j.jurisdiction_id, j.state_code, j.jurisdiction_type, j.geoid::text as geoid,
        coalesce(nullif(btrim(j.name), ''), j.display_name) as jurisdiction_name
    from {{ ref('jurisdictions') }} as j
    where j.jurisdiction_type in ('county', 'city', 'town', 'municipality')
),

by_name as (
    select state_code, lower(btrim(jurisdiction_name)) as name_key, min(jurisdiction_id) as jurisdiction_id
    from drawable
    group by 1, 2
    having count(*) = 1
),

-- Which place most of a YouTube channel's recordings carry: one video filed under another place is not trusted.
video_channel as (
    select e.video_id, max(e.channel_id) as channel_id
    from {{ ref('event_youtube_with_jurisdiction') }} as e
    where e.video_id in (select video_id from meeting where source = 'youtube')
    group by e.video_id
),

channel_place as (
    select distinct on (c.channel_id)
        c.channel_id,
        lower(btrim(c.jurisdiction_name))                             as name_key,
        c.videos,
        (c.videos::numeric / sum(c.videos) over (partition by c.channel_id)) as share,
        sum(c.videos) over (partition by c.channel_id)                as channel_videos
    from (
        select e.channel_id, e.jurisdiction_name, count(*) as videos
        from {{ ref('event_youtube_with_jurisdiction') }} as e
        where e.channel_id in (select channel_id from video_channel where channel_id is not null)
          and e.jurisdiction_name is not null
        group by 1, 2
    ) as c
    order by c.channel_id, c.videos desc, c.jurisdiction_name
),

matched as (
    select
        m.*,
        ut.units, ut.units_read, ut.max_on_topic_p,
        d.jurisdiction_id   as id_match,
        d.jurisdiction_type as id_type,
        n.jurisdiction_id   as name_match,
        (cp.channel_id is not null and cp.channel_videos >= 10 and cp.share >= 0.8
            and cp.name_key <> lower(btrim(coalesce(m.jurisdiction_name, '')))) as channel_elsewhere
    from meeting as m
    left join unit_topic as ut on ut.video_id = m.video_id
    left join drawable as d on d.jurisdiction_id = m.jurisdiction_id
    left join by_name as n
        on n.state_code = m.state_code and n.name_key = lower(btrim(m.jurisdiction_name))
    left join video_channel as vc on vc.video_id = m.video_id
    left join channel_place as cp on cp.channel_id = vc.channel_id
),

placed as (
    select
        x.*,
        (case
            when x.channel_elsewhere then null
            when x.id_match is not null
                 and ((lower(coalesce(x.jurisdiction_name, '')) ~ '\y(county|parish)\y') = (x.id_type = 'county'))
                then x.id_match
            when x.id_match is null and x.jurisdiction_id is null then x.name_match
         end) as placed_id,
        (case
            when x.channel_elsewhere then 'channel_mostly_elsewhere'
            when x.id_match is not null
                 and ((lower(coalesce(x.jurisdiction_name, '')) ~ '\y(county|parish)\y') <> (x.id_type = 'county'))
                then 'name_and_id_disagree'
            when x.id_match is null and x.jurisdiction_id is not null then 'no_drawable_government'
            when x.id_match is null and x.name_match is null then 'no_single_name_match'
         end) as place_problem
    from matched as x
)

select
    p.video_id::text                       as video_id,
    p.source::text                         as source,
    p.meeting_id::text                     as meeting_id,
    p.state_code::text                     as state_code,
    {{ state_code_to_name('p.state_code') }}::text as state,
    p.meeting_date::date                   as meeting_date,
    p.status::text                         as status,
    p.same_meeting_as::text                as same_meeting_as,
    coalesce(p.units, 0)::integer          as units,
    coalesce(p.units_read, 0)::integer     as units_read,
    p.max_on_topic_p::numeric(6, 4)        as max_on_topic_p,
    (case
        when p.status <> 'read' then null
        when p.max_on_topic_p >= 0.8 then 'confirmed'
        when p.max_on_topic_p <= 0.2 then 'not_data_centers'
        else 'unclear'
     end)::text                            as discussion,
    (case when c.county_geoid is not null then j.jurisdiction_id end)::text     as jurisdiction_id,
    (case when c.county_geoid is not null then j.jurisdiction_name end)::text   as jurisdiction_name,
    (case when c.county_geoid is not null then j.jurisdiction_type end)::text   as jurisdiction_type,
    c.county_geoid::text                   as county_geoid,
    (case
        when c.county_geoid is null then null
        when p.jurisdiction_id is not null then 'jurisdiction_id'
        else 'exact_name'
     end)::text                            as place_basis,
    (case
        when c.county_geoid is not null then null
        when p.place_problem is not null then p.place_problem
        else 'no_county'
     end)::text                            as unplaced_reason
from placed as p
left join drawable as j on j.jurisdiction_id = p.placed_id
left join {{ ref('jurisdiction_county_crosswalk') }} as x
    on j.jurisdiction_type <> 'county' and x.geoid::text = j.geoid
left join lateral (
    select (case when j.jurisdiction_type = 'county' then j.geoid else x.county_fips::text end) as county_geoid
) as c on true
