/*
    public.meeting_reading — one Claude Pass 2 read of a meeting (#3076, plan #3040 section 7). Grain: one row per
    (video_id, prompt_version): the newest report whose code checks passed (stg_meeting_pass2.is_latest_passed).

    A meeting is placed on a government through meeting_video_jurisdiction (the attribution every topic map uses); one
    that has none keeps null jurisdiction_id, state_code and state. A meeting read from its OpenPublica recording
    (video_id 'openpublica:<meeting_id>', #3217) has no YouTube attribution, so it is placed on the government
    meeting_openpublica lists it under, and its video_url is the recording it was read from (the archive.org copy, else
    the government's own page). The place_heard the model heard in the transcript
    is kept beside it, and not used to place the meeting.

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

place as (
    select
        m.video_id,
        j.jurisdiction_id,
        j.state_code,
        j.state_name as state
    from {{ ref('meeting_video_jurisdiction') }} as m
    join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = m.jurisdiction_id
    union all
    select
        o.video_id,
        j.jurisdiction_id,
        j.state_code,
        j.state_name as state
    from openpublica as o
    join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = o.jurisdiction_id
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
left join turns as t on t.video_id = l.video_id and t.transcript_id = l.transcript_id
