/*
    public.meeting_vote (#1999): one row per vote spoken in a government meeting transcript, found without AI by
    llm.votes.extract_votes. Grain: one row per (video_id, vote_no). Motion, call and passage are verbatim; result,
    tallies and unanimous are set only when the transcript says them. video_url jumps to the vote when the captions are
    timed. The jurisdiction, state and date come from event_youtube_with_jurisdiction, as the other video-level marts
    take them. Empty until the extractor has run.
*/

with vote as (
    select * from {{ ref('stg_votes__meeting_vote') }}
),

video as (
    select distinct on (video_id)
        video_id,
        nullif(trim(jurisdiction_id), '') as jurisdiction_id,
        jurisdiction_name,
        state_code,
        state,
        event_date
    from {{ ref('event_youtube_with_jurisdiction') }}
    order by video_id
),

known_jurisdictions as (
    select jurisdiction_id from {{ ref('jurisdictions') }}
)

select
    md5(v.video_id || '|' || v.vote_no::text)::text                        as meeting_vote_id,
    v.video_id::text                                                       as video_id,
    v.vote_no::integer                                                     as vote_no,
    j.jurisdiction_id::text                                                as jurisdiction_id,
    m.state_code::text                                                     as state_code,
    m.state::text                                                          as state,
    m.jurisdiction_name::text                                              as jurisdiction_name,
    (case when m.event_date > current_date then null else m.event_date end)::date as event_date,
    v.start_seconds::numeric                                               as start_seconds,
    (case
        when v.start_seconds is not null
            then 'https://www.youtube.com/watch?v=' || v.video_id || '&t=' || floor(v.start_seconds)::int || 's'
        else 'https://www.youtube.com/watch?v=' || v.video_id
    end)::text                                                             as video_url,
    v.motion_text::text                                                    as motion_text,
    v.result::text                                                         as result,
    v.ayes::integer                                                        as ayes,
    v.nays::integer                                                        as nays,
    v.abstentions::integer                                                 as abstentions,
    v.unanimous::boolean                                                   as unanimous,
    v.no_opposition::boolean                                               as no_opposition,
    v.call_text::text                                                      as call_text,
    v.passage::text                                                        as passage,
    v.extractor_version::text                                              as extractor_version
from vote as v
left join video as m on m.video_id = v.video_id
left join known_jurisdictions as j on j.jurisdiction_id = m.jurisdiction_id
