/*
    public.meeting_reading — one Claude Pass 2 read of a meeting (#3076, plan #3040 section 7). Grain: one row per
    video_id (any prompt version, #3260): the newest report whose code checks passed (stg_meeting_pass2.is_latest_passed).

    PLACE: a meeting is placed on a government by the first of these that knows it (#3229):
      1. meeting_video_jurisdiction: the YouTube channel attribution, the one topic_place_meeting (the county map) uses;
      2. meeting_openpublica, for a meeting read from its OpenPublica recording (video_id 'openpublica:<meeting_id>',
         #3217), which has no YouTube attribution; its video_url is the recording it was read from (the archive.org
         copy, else the government's own page);
      2b. stg_manual_recording, for a meeting a person saved by hand from Facebook (video_id 'facebook:<id>', #3465),
         placed at the government the person named; its video_url is the Facebook link it was saved from;
      3. the place the topic maps count the meeting under: its topic_transcript_link state_code and jurisdiction_name
         (event_documents' place: the golden event, else the YouTube catalog, else LocalView's own record of the
         meeting). It is placed only when exactly one government in that state has that name (else exactly one
         jurisdiction of any kind), so it lands on the place the maps name and never a guess. This places the LocalView
         meetings, which have no channel attribution (int_events_localview's own resolution is not used; it filed AL
         Jackson County under Jackson city until #3232).
    A meeting none of them places keeps null jurisdiction_id, state_code and state. The place_heard the model heard in
    the transcript is kept beside it, and not used to place the meeting.

    SOURCE: every row carries video_id and video_url (the recording it was read from) and loaded_at (when the report
    reached bronze), so a reader can go back to the source and say how current the read is (AGENTS.md, context).

    PK : (video_id, prompt_version)
    FK : jurisdiction_id -> jurisdictions
*/

with latest as (
    select * from {{ ref('stg_meeting_pass2') }} where is_latest_passed
),

-- #3217: the OpenPublica meetings read from their own recording ('openpublica:' ids never come from YouTube)
openpublica as (
    select
        'openpublica:' || o.meeting_id                                     as video_id,
        o.jurisdiction_id,
        coalesce(nullif(trim(o.video_url), ''), nullif(trim(o.source_url), '')) as recording_url
    from {{ ref('meeting_openpublica') }} as o
    where 'openpublica:' || o.meeting_id in (select video_id from latest)
),

-- #3465: recordings a person saved by hand (Facebook), placed at the government the person named
manual as (
    select r.recording_id as video_id, r.jurisdiction_id, r.source_url as recording_url
    from {{ ref('stg_manual_recording') }} as r
    where r.recording_id in (select video_id from latest)
),

-- 1 and 2: the YouTube channel attribution, then OpenPublica's own listing and the hand-saved recordings
attributed as (
    select m.video_id, m.jurisdiction_id
    from {{ ref('meeting_video_jurisdiction') }} as m
    union all
    select o.video_id, o.jurisdiction_id
    from openpublica as o
    union all
    select r.video_id, r.jurisdiction_id
    from manual as r
),

-- 3 (#3229): the place the topic maps count a read meeting under, one per video
topic_link_place as (
    select l.video_id, min(l.state_code) as state_code, min(lower(trim(l.jurisdiction_name))) as place_name
    from {{ ref('topic_transcript_link') }} as l
    where l.video_id in (select video_id from latest)
      and l.state_code is not null
      and nullif(trim(l.jurisdiction_name), '') is not null
    group by l.video_id
    having count(distinct (l.state_code, lower(trim(l.jurisdiction_name)))) = 1
),

-- the one jurisdiction a (state, name) names: the only government with that name, else the only jurisdiction of any kind
named_jurisdiction as (
    select
        j.state_code,
        lower(trim(coalesce(nullif(trim(j.name), ''), j.display_name))) as place_name,
        case
            when count(*) filter (where j.is_government) = 1 then min(j.jurisdiction_id) filter (where j.is_government)
            when count(*) filter (where j.is_government) = 0 and count(*) = 1 then min(j.jurisdiction_id)
        end as jurisdiction_id
    from {{ ref('jurisdictions') }} as j
    where j.state_code in (select state_code from topic_link_place)
    group by 1, 2
),

topic_placed as (
    select t.video_id, n.jurisdiction_id
    from topic_link_place as t
    join named_jurisdiction as n on n.state_code = t.state_code and n.place_name = t.place_name
    where n.jurisdiction_id is not null
      and t.video_id not in (select video_id from attributed)
),

place as (
    select
        a.video_id,
        j.jurisdiction_id,
        j.state_code,
        j.state_name as state
    from (
        select video_id, jurisdiction_id from attributed
        union all
        select video_id, jurisdiction_id from topic_placed
    ) as a
    join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = a.jurisdiction_id
),

turns as (
    select video_id, transcript_id, count(*) as turns_loaded
    from {{ ref('stg_meeting_pass2_turn') }}
    group by video_id, transcript_id
)

select
    l.video_id::text                                                       as video_id,
    l.prompt_version::text                                                 as prompt_version,
    case when l.video_id like 'openpublica:%' then op.recording_url
         when mr.video_id is not null then mr.recording_url
         else 'https://www.youtube.com/watch?v=' || l.video_id end::text   as video_url,
    l.summary_title::text                                                  as summary_title,
    l.summary_text::text                                                   as summary_text,
    l.body_heard::text                                                     as body_heard,
    l.place_heard::text                                                    as place_heard,
    l.is_public_meeting::boolean                                           as is_public_meeting,
    p.jurisdiction_id::text                                                as jurisdiction_id,
    p.state_code::text                                                     as state_code,
    p.state::text                                                          as state,
    l.model::text                                                          as model,
    l.cost_usd::numeric(10, 5)                                             as cost_usd,
    l.run_at::timestamptz                                                  as read_at,
    coalesce(t.turns_loaded, 0)::integer                                   as turn_count,
    jsonb_array_length(l.items)::integer                                   as item_count,
    jsonb_array_length(l.votes)::integer                                   as vote_count,
    jsonb_array_length(l.sides_kept)::integer                              as side_count,
    l.source_file::text                                                    as source_file,
    l.loaded_at::timestamptz                                               as loaded_at
from latest as l
left join place as p on p.video_id = l.video_id
left join openpublica as op on op.video_id = l.video_id
left join manual as mr on mr.video_id = l.video_id
left join turns as t on t.video_id = l.video_id and t.transcript_id = l.transcript_id
