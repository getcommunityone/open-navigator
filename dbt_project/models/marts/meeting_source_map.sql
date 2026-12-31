{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'serving', 'transcripts', 'openpublica', 'meeting_key'],
        contract={'enforced': true},
        indexes=[
            {'columns': ['meeting_key']},
            {'columns': ['jurisdiction_id', 'meeting_date']}
        ]
    )
}}

/*
    public.meeting_source_map — one government meeting, one meeting_key (#3218).

    The same meeting can reach us more than once: as a YouTube video (our catalog or LocalView), as an archive.org
    recording ('ia:<identifier>', #5700), as a meeting platform's captions (Granicus, '<platform>:<uid>'), and as an Open
    Publica meeting ('openpublica:<id>'). Counting each copy would count the meeting two or three times. This model gives every copy the key of the one meeting.

    GRAIN: one row per source id: every recorded meeting in int_recorded_meeting (the catalog recorded_meeting_year
    and the topic counts read), plus every Open Publica meeting with no usable transcript.
    PK : source_id.  meeting_key is the source_id of the meeting's main copy, so every key is itself a row.
    FK : jurisdiction_id -> jurisdictions.

    THE RULE. No match beats a wrong merge: a copy that nothing proves is a copy stays its own meeting.
    Two YouTube videos of one government, or a YouTube video and an archive.org recording (#3272, #3010, #5700,
    int_meeting_copy__youtube), a and b with the same date and title:
      a. same_title_overlap: the shorter one's words are in the longer one, passage for passage; or
      b. same_meeting_part: the titles give different part numbers ("Part 1", "Part 2"). The lowest part is the main
         one. The parts are one meeting but not one recording: don't read or show one in place of another.
      c. same_words: under any titles, most of the shorter one's words are in the other (a second channel, a clip).
    An Open Publica copy, only onto a YouTube, archive.org or platform copy (the one we play and read), and then onto that copy's
    own main video when a, b or c gives it one:
      1. same_recording: Open Publica's own recording is the YouTube video (their source_url names it), or the archive.org
         copy of that video.
      2. same_clip: Open Publica's source_url is the same Granicus clip (portal and clip_id) whose captions we hold.
      3. transcript_overlap: the two transcripts share the same spoken lines (int_meeting_copy__overlap). Both are cut
         to their first and last 8,000 characters (about 10 minutes of speech each), lower-cased into words, and split
         into 6-word runs; one run in four is kept, chosen by its hash, so both sides keep the same ones. Runs found in
         more than 3 of the candidate transcripts (the pledge, "all in favor say aye", a place's usual opening) are
         dropped. The score is the shared runs over the smaller transcript's runs. Candidates are the same government
         (jurisdiction_id) with the YouTube date from 7 days before the earliest Open Publica date to 2 days after the
         latest; the window only narrows the search. Only each Open Publica meeting's best-scoring candidate can match,
         and only when the evidence agrees:
           - strong overlap alone: a score of at least 0.20 with at least 60 shared runs; or
           - some overlap (a score of at least 0.05 with at least 15 shared runs) and a date that agrees: the YouTube
             copy's catalog or title date within one day of Open Publica's title, corrected or raw date.
         Measured on 2,998 scored pairs (2026-12-11): above 0.20 the titles name the same meeting even where Open
         Publica's date is 2 to 7 days late; between 0.05 and 0.15 a few pairs are different meetings of the same
         government a few days apart (a city council and a county commission two days later, a planning commission and
         a utilities board a week apart), and every one of those has dates that disagree.
    The date alone, the title and the body are never enough to merge: Open Publica's date is wrong too often (#3218:
    Birmingham's 2026-04-28 council meeting is on YouTube dated 04-29, and two committee meetings of 04-27 are dated
    04-28; Open Publica's date differs from the government's own Granicus clip date in 15% of the meetings where we
    hold both, almost always 1 to 5 days late).

    meeting_date is the meeting's date, the same on every copy: the YouTube or platform copy's date when one is
    matched, or the date in the YouTube title when that falls up to 45 days before the catalog date (the catalog
    date is often the upload day, and some channels post weeks later). With no date in the title, Open Publica's date is
    taken when it is the earlier one, up to 45 days: a recording is posted after its meeting, never before (#5709). Open
    Publica's date is the day before when the government's own listing has that body's meeting then and none on the day
    itself (int_openpublica_meeting__platform_date, #5707). With no copy matched, it is the Granicus clip's date when
    Open Publica's recording is a clip we hold; else the copy's own date. source_meeting_date is the copy's own date as
    recorded.

    No LLM, rebuilt on every dbt run. Consumers count meeting_key, not source_id, and keep one row per key
    (recorded_meeting_year, topic_meeting_year).
*/

{%- set min_score = 0.05 -%}
{%- set min_shared = 15 -%}
{%- set strong_score = 0.20 -%}
{%- set strong_shared = 60 -%}
{%- set date_days = 1 -%}
{%- set posted_late_days = 45 -%}

with recorded as (
    select
        r.video_id::text          as source_id,
        r.meeting_date,
        r.state_code,
        r.state,
        r.jurisdiction_id,
        r.jurisdiction_name,
        r.title
    from {{ ref('int_recorded_meeting') }} as r
),

op as (
    select
        'openpublica:' || o.meeting_id                       as source_id,
        o.meeting_id,
        o.meeting_date                                        as op_meeting_date,
        coalesce(l.listed_date, o.meeting_date)               as op_day,
        o.openpublica_meeting_date                            as op_raw_date,
        {{ date_in_title('o.title') }}                        as op_title_date,
        nullif(trim(o.video_id), '')                          as op_video_id,
        lower(split_part(split_part(o.source_url, '://', 2), '/', 1)) as source_host,
        substring(o.source_url from '[?&]clip_id=([0-9]+)')  as clip_id,
        o.jurisdiction_id,
        o.jurisdiction_name,
        o.state_code,
        o.state_name
    from {{ ref('meeting_openpublica') }} as o
    left join {{ ref('int_openpublica_meeting__platform_date') }} as l on l.meeting_id = o.meeting_id
),

-- The non-Open Publica copies: YouTube (catalog, LocalView), archive.org and platform captions.
recording as (
    select r.*, {{ date_in_title('r.title') }} as title_date
    from recorded as r
    where r.source_id not like 'openpublica:%'
),

-- The Granicus clip behind a platform copy we hold captions for.
platform_clip as (
    select p.platform || ':' || p.meeting_uid as source_id, lower(p.portal) as source_host, p.video_clip_id as clip_id,
           p.meeting_date as clip_date
    from {{ ref('stg_bronze_platform_meeting') }} as p
    where p.video_clip_id is not null and p.portal is not null
),

-- An archive.org item that is a YouTube video. It has a row in recording only when that video's own transcript isn't held.
archive_video as (
    select a.youtube_video_id as video_id, min('ia:' || a.identifier) as source_id
    from {{ ref('meeting_internet_archive') }} as a
    join recording as r on r.source_id = 'ia:' || a.identifier
    where a.youtube_video_id is not null
    group by a.youtube_video_id
),

same_recording as (
    select o.source_id as op_id, r.source_id as rec_id, 'same_recording'::text as match_rule, null::numeric as score
    from op as o
    left join archive_video as a on a.video_id = o.op_video_id
    join recording as r on r.source_id = coalesce(a.source_id, o.op_video_id)
),

same_clip as (
    select distinct on (o.source_id)
        o.source_id as op_id, r.source_id as rec_id, 'same_clip'::text as match_rule, null::numeric as score
    from op as o
    join platform_clip as c on c.source_host = o.source_host and c.clip_id = o.clip_id
    join recording as r on r.source_id = c.source_id
    where not exists (select 1 from same_recording as s where s.op_id = o.source_id)
    order by o.source_id, r.source_id
),

-- Every scored pair, ranked within its Open Publica meeting, with whether any date on the two sides agrees.
overlap_pair as (
    select
        v.op_id,
        v.rec_id,
        v.score,
        v.shared_runs,
        row_number() over (partition by v.op_id order by v.score desc, v.rec_id) as rank_for_op,
        exists (
            select 1
            from unnest(array[r.meeting_date, r.title_date]) as rd (d)
            cross join unnest(array[o.op_meeting_date, o.op_raw_date, o.op_title_date]) as od (d)
            where abs(rd.d - od.d) <= {{ date_days }}
        ) as dates_agree
    from {{ ref('int_meeting_copy__overlap') }} as v
    join recording as r on r.source_id = v.rec_id
    join op as o on o.source_id = v.op_id
    where v.shared_runs >= {{ min_shared }}
),

transcript_overlap as (
    select p.op_id, p.rec_id, 'transcript_overlap'::text as match_rule, p.score
    from overlap_pair as p
    where p.rank_for_op = 1
      and p.score >= {{ min_score }}
      and (p.dates_agree or (p.score >= {{ strong_score }} and p.shared_runs >= {{ strong_shared }}))
      and not exists (select 1 from same_recording as s where s.op_id = p.op_id)
      and not exists (select 1 from same_clip as s where s.op_id = p.op_id)
),

matched as (
    select * from same_recording
    union all
    select * from same_clip
    union all
    select * from transcript_overlap
),

-- #3272: YouTube videos that belong to another YouTube video's meeting. main_id never has a row of its own there.
youtube_copy as (
    select y.video_id, y.main_id, y.match_rule, y.match_score
    from {{ ref('int_meeting_copy__youtube') }} as y
    join recording as r on r.source_id = y.main_id
),

-- #5709: the earliest day Open Publica gives a meeting whose copy is this recording.
op_first_date as (
    select coalesce(y.main_id, m.rec_id) as source_id, min(o.op_day) as op_date
    from matched as m
    join op as o on o.source_id = m.op_id
    left join youtube_copy as y on y.video_id = m.rec_id
    group by 1
),

recording_date as (
    select
        r.source_id,
        case
            when r.title_date between r.meeting_date - {{ posted_late_days }} and r.meeting_date then r.title_date
            -- No date in the title: a YouTube or archive.org date is then the upload day, and a meeting is never after that.
            when r.title_date is null and {{ is_copy_candidate('r.source_id') }}
                 and f.op_date between r.meeting_date - {{ posted_late_days }} and r.meeting_date
                then f.op_date
            else r.meeting_date
        end as meeting_date
    from recording as r
    left join op_first_date as f on f.source_id = r.source_id
),

op_clip_date as (
    select o.source_id, min(c.clip_date) as clip_date
    from op as o
    join platform_clip as c on c.source_host = o.source_host and c.clip_id = o.clip_id
    group by o.source_id
),

source as (
    select
        r.source_id,
        case when r.source_id like 'openpublica:%' then 'openpublica'
             when r.source_id like 'ia:%' then 'internet_archive'
             when r.source_id ~ '^[a-z_]+:' then 'platform'
             else 'youtube' end                   as source,
        true                                      as is_recorded,
        r.meeting_date                            as source_meeting_date,
        r.state_code,
        r.state,
        r.jurisdiction_id,
        r.jurisdiction_name
    from recorded as r

    union all

    -- Open Publica meetings with no usable transcript: never counted, kept so every copy has a key.
    select
        o.source_id, 'openpublica', false, o.op_meeting_date, o.state_code, o.state_name,
        j.jurisdiction_id::text, o.jurisdiction_name
    from op as o
    left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id::text = o.jurisdiction_id
    where not exists (select 1 from recorded as r where r.source_id = o.source_id)
)

select
    s.source_id::text                                                       as source_id,
    coalesce(yk.main_id, m.rec_id, s.source_id)::text                       as meeting_key,
    s.source::text                                                          as source,
    coalesce(m.match_rule, yk.match_rule, 'own')::text                      as match_rule,
    case when m.op_id is null then yk.match_score else m.score end::numeric  as match_score,
    coalesce(rd_key.meeting_date, oc.clip_date, od.op_day, s.source_meeting_date)::date as meeting_date,
    s.source_meeting_date::date                                             as source_meeting_date,
    s.is_recorded::boolean                                                  as is_recorded,
    s.state_code::text                                                      as state_code,
    s.state::text                                                           as state,
    s.jurisdiction_id::text                                                 as jurisdiction_id,
    s.jurisdiction_name::text                                               as jurisdiction_name
from source as s
left join matched as m on m.op_id = s.source_id
left join youtube_copy as yk on yk.video_id = coalesce(m.rec_id, s.source_id)
left join recording_date as rd_key on rd_key.source_id = coalesce(yk.main_id, m.rec_id, s.source_id)
left join op_clip_date as oc on oc.source_id = s.source_id
left join op as od on od.source_id = s.source_id
