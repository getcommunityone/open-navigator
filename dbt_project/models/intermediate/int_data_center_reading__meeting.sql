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

    #3025: the rules live in int_topic_reading__meeting, which holds every topic; this is its data center rows,
    under the names the data center marts and API already use.
*/

select
    m.video_id,
    m.source,
    m.meeting_id,
    m.state_code,
    m.state,
    m.meeting_date,
    m.status,
    m.same_meeting_as,
    m.units,
    m.units_read,
    m.max_on_topic_p,
    (case when m.discussion = 'not_topic' then 'not_data_centers' else m.discussion end)::text as discussion,
    m.jurisdiction_id,
    m.jurisdiction_name,
    m.jurisdiction_type,
    m.county_geoid,
    m.place_basis,
    m.unplaced_reason
from {{ ref('int_topic_reading__meeting') }} as m
where m.topic_slug = 'data-centers'
