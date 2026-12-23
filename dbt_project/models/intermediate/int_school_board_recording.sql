{{
    config(
        materialized='table',
        tags=['intermediate', 'privacy', 'meeting_body'],
        indexes=[{'columns': ['video_id'], 'unique': True}]
    )
}}

/*
    School board recordings (#3011): ONE place that says which recordings are school board meetings, so the data
    center, topic and comment marts hold them out together (AGENTS.md, "Minors and students": a child or student named
    in a school board meeting must never be named, quoted, tagged or counted on a public page).

    READS: the YouTube catalog, Open Publica, and recordings outside the catalog such as LocalView's (#2931).

    GRAIN: one row per video_id that is a school board recording; a recording that is not one has no row.
    PK   : video_id (the YouTube id, or 'openpublica:' || meeting_id for an Open Publica meeting).

    matched_by (first rule that fits):
      name     the government is a school district, or its name says school, ISD, USD or board of education (the rule
               meeting_speaker_intro and int_trending_term__meeting already apply);
      title    the title says school board / district / committee, board of education, BOE, USD, ISD (the same rule),
               or a district acronym ("MPS Board Meeting", "CUSD Board Meeting"). "BOE" next to "commission", "CRA"
               or "equalization" is a county Board of Equalization, not a school board;
      channel  a bare "Board Meeting" title on a channel with at least 2 other recordings caught by name or title:
               a school board's channel filed under a city or county ("Board Meeting | 11-10-2026" on the channel that
               posts "MPS Board Meeting"). Only a bare "[Special] [Called] Board Meeting" title inherits.
      reading  the unit readings (#3006) held the meeting back as a school board from its captions (superintendent 10+
               times, school words over 3x council words): stg_meeting_reading__meeting status 'school_board' (#3323).
               It is the last rule, so it only adds recordings the name, title and channel rules miss. The dbt test
               assert_school_board_recording_held_out_of_data_center pins the ones found before.
*/

with youtube as (
    select distinct on (video_id)
        video_id,
        nullif(trim(title), '')             as title,
        nullif(trim(jurisdiction_name), '') as jurisdiction_name,
        nullif(trim(jurisdiction_type), '') as jurisdiction_type,
        nullif(trim(channel_id), '')        as channel_id
    from {{ ref('event_youtube_with_jurisdiction') }}
    where nullif(trim(video_id), '') is not null
    order by video_id, event_date desc nulls last
),

openpublica as (
    select
        'openpublica:' || meeting_id as video_id,
        nullif(trim(title), '')             as title,
        nullif(trim(jurisdiction_name), '') as jurisdiction_name,
        nullif(trim(jurisdiction_type), '') as jurisdiction_type,
        null::text                          as channel_id
    from {{ ref('meeting_openpublica') }}
),

recordings as (
    select * from youtube
    union all
    select * from openpublica
    union all
    -- #2931: LocalView and vendor recordings that aren't in the YouTube catalog.
    select video_id, title, jurisdiction_name, jurisdiction_type, channel_id
    from {{ ref('int_uncatalogued_recording') }}
),

direct as (
    select
        r.*,
        case
            when r.jurisdiction_type = 'school_district'
              or coalesce(r.jurisdiction_name, '') ~* '(school|\misd\M|\musd\M|board\s+of\s+ed)'
                then 'name'
            when coalesce(r.title, '') ~* ('(schools?\s+board|school\s+district|school\s+committee|board\s+of\s+ed'
                    || '|\musd\M|\misd\M|board\s+of\s+trustees.*school|student)')
                then 'title'
            when coalesce(r.title, '') ~* '\mboe\M'
             and coalesce(r.title, '') !~* '(equaliz|\mcra\M|commission)'
                then 'title'
            when coalesce(r.title, '') ~ '\m[A-Z]{1,5}(PS|CUSD|CS|SD)\M[:\s-]+(([Ss]pecial|[Rr]egular|SPECIAL|REGULAR)\s+)?([Bb]oard|BOARD)'
                then 'title'
        end as matched_by
    from recordings as r
),

school_channels as (
    select channel_id
    from direct
    where matched_by is not null and channel_id is not null
    group by channel_id
    having count(*) >= 2
),

rule_matched as (
    select
        d.video_id::text          as video_id,
        d.title::text             as title,
        d.jurisdiction_name::text as jurisdiction_name,
        d.channel_id::text        as channel_id,
        coalesce(
            d.matched_by,
            case
                when d.channel_id in (select channel_id from school_channels)
                 and coalesce(d.title, '') ~* '^\s*((special|regular|called)\s+)*(call(ed)?\s+)?board\s+meeting'
                    then 'channel'
            end
        )::text                   as matched_by
    from direct as d
    where d.matched_by is not null
       or (d.channel_id in (select channel_id from school_channels)
           and coalesce(d.title, '') ~* '^\s*((special|regular|called)\s+)*(call(ed)?\s+)?board\s+meeting')
),

-- #3323: the readings' own school board status, for recordings no rule above caught. Title, place and channel come from
-- the recording when we hold it, else from the reading.
reading as (
    select distinct on (m.video_id)
        m.video_id,
        coalesce(r.title, m.meeting_title)                 as title,
        coalesce(r.jurisdiction_name, m.jurisdiction_name) as jurisdiction_name,
        r.channel_id
    from {{ ref('stg_meeting_reading__meeting') }} as m
    left join recordings as r on r.video_id = m.video_id
    where m.status = 'school_board'
      and m.video_id not in (select video_id from rule_matched)
    order by m.video_id, m.built_at desc nulls last
)

select video_id, title, jurisdiction_name, channel_id, matched_by from rule_matched
union all
select
    video_id::text          as video_id,
    title::text             as title,
    jurisdiction_name::text as jurisdiction_name,
    channel_id::text        as channel_id,
    'reading'::text         as matched_by
from reading
