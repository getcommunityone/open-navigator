{{ config(materialized='table', tags=['intermediate', 'unit_readings'],
          indexes=[{'columns': ['topic_slug', 'video_id'], 'unique': true}]) }}

/*
    int_topic_reading__meeting (#3025, from #3006): every meeting considered for a topic's unit readings, with the two
    facts the marts need about it. Grain: one row per topic and meeting (topic_slug, video_id; an Open Publica meeting
    is 'openpublica:<meeting_id>'). Every topic the unit builder has run for is here, data centers included.

    1. Did the topic come up? (discussion) From Jev's on-topic answer over the meeting's units for that topic:
         confirmed   at least one unit is about the topic at 0.8 or more
         not_topic   every unit is at 0.2 or less (another sense of the keyword, a passing word)
         unclear     anything between: left out of the counts, never guessed
       Null for a meeting the builder held back (status <> 'read').
       The on-topic answers of a topic are used only when they passed the topic gate (seed unit_reading_gate),
       measured apart for speech units (85% of at least 20 compared, kinds added up) and for windows (85% of at least
       10 compared). An answer below its gate is not used: it confirms nothing, and a meeting that has one is never
       called not_topic. Until a gate passes, every read meeting of the topic is unclear.

    2. Where does it count? (jurisdiction_id, county_geoid) Never guessed:
         jurisdiction_id  the source's id, when its type agrees with the name ("... County" is a county)
         exact_name       no id, and the name is exactly one drawable government of the state
       and it stays unplaced (unplaced_reason) when the name and the id disagree, when no government or several match,
       when most of the YouTube channel's recordings belong to another place (a county commission's recording filed
       under a town), or when the government has no county (a school district, a place the crosswalk lacks).
       A county is its own county; a city or town takes jurisdiction_county_crosswalk's, as the topic map does (#2916).
*/

with meeting as (
    select m.*, t.topic_id::integer as topic_id
    from {{ ref('stg_meeting_reading__meeting') }} as m
    left join {{ ref('curated_topics') }} as t on t.query_id = m.topic_slug
),

topic_gate as (
    -- "Is this about the topic?" is measured apart for windows and for speech units (comment, turn, op_speaker_turn,
    -- summary_bullet): a window is a passage around a keyword with no speaker, and most meetings are confirmed by one,
    -- so it has to pass on its own labels. One row per topic, question version, model and group.
    -- Speech units: 85% of at least 20 compared, added up over the kinds. Windows: 85% of at least 10 compared.
    select
        g.topic_slug,
        g.question_version,
        g.model,
        (g.unit_kind = 'window') as is_window,
        (sum(g.topic_compared) >= (case when bool_and(g.unit_kind = 'window') then 10 else 20 end)
            and sum(g.topic_agreed)::numeric / nullif(sum(g.topic_compared), 0) >= 0.85) as publish_topic
    from {{ ref('unit_reading_gate') }} as g
    group by g.topic_slug, g.question_version, g.model, (g.unit_kind = 'window')
),

unit_topic as (
    select
        u.topic_slug,
        u.video_id,
        count(*)::integer                as units,
        count(r.video_id)::integer       as units_read,
        max(r.on_topic_p) filter (where tg.publish_topic) as max_on_topic_p,
        -- Units that were read but whose on-topic answer may not be used (their group is below its gate).
        count(r.video_id) filter (where not coalesce(tg.publish_topic, false))::integer as units_read_not_usable
    from {{ ref('stg_meeting_reading__unit') }} as u
    left join {{ ref('stg_jev__meeting_unit_reading') }} as r
        on r.topic_slug = u.topic_slug and r.video_id = u.video_id and r.start_key = u.start_key
       and r.sent_text_sha256 = u.sent_text_sha256
    left join topic_gate as tg
        on tg.topic_slug = r.topic_slug and tg.question_version = r.question_version and tg.model = r.model
       and tg.is_window = (u.unit_kind = 'window')
    where not u.possible_minor
    group by u.topic_slug, u.video_id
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
        ut.units, ut.units_read, ut.max_on_topic_p, ut.units_read_not_usable,
        d.jurisdiction_id   as id_match,
        d.jurisdiction_type as id_type,
        n.jurisdiction_id   as name_match,
        (cp.channel_id is not null and cp.channel_videos >= 10 and cp.share >= 0.8
            and cp.name_key <> lower(btrim(coalesce(m.jurisdiction_name, '')))) as channel_elsewhere
    from meeting as m
    left join unit_topic as ut on ut.topic_slug = m.topic_slug and ut.video_id = m.video_id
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
    p.topic_slug::text                     as topic_slug,
    p.topic_id::integer                    as topic_id,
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
        when p.max_on_topic_p <= 0.2 and coalesce(p.units_read_not_usable, 0) = 0 then 'not_topic'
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
