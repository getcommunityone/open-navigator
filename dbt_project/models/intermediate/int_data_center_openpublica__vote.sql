{{ config(materialized='table', tags=['intermediate', 'data_centers', 'openpublica']) }}

/*
    Open Publica recorded votes on a data center item (#2904).
    Grain: one row per openpublica_meeting_vote_id that is about a data center.

    A vote is about a data center when its own words (item label or outcome text) say a data center word
    (data_center_regex), or a public comment that says one is linked to it (openpublica_meeting_comment.
    openpublica_meeting_vote_id, by item number or Jev-confirmed, #2779). Open Publica's summaries are AI-written,
    so this is a keyword reading of their wording, as in data_center_decision.

    DEDUP: a meeting that is also a YouTube recording we read (video_id in the YouTube passages) is left out: its
    votes come from our own analysis of the recording. meeting_key is 'openpublica:' || meeting_id, the key the
    data center marts use as video_id.

    A tally (yes_count, no_count) is kept only when both are present; vote_side is not derived here.
*/

with youtube_videos as (
    select distinct video_id from {{ ref('int_data_center_transcript__passage') }}
),

linked as (
    select distinct c.openpublica_meeting_vote_id
    from {{ ref('openpublica_meeting_comment') }} as c
    where c.openpublica_meeting_vote_id is not null
      and c.comment_text ~* '{{ data_center_regex() }}'
)

select
    v.openpublica_meeting_vote_id::text         as openpublica_meeting_vote_id,
    v.meeting_id::text                          as meeting_id,
    ('openpublica:' || v.meeting_id)::text      as meeting_key,
    v.vote_index::integer                       as vote_index,
    v.item_label::text                          as item_label,
    v.outcome::text                             as outcome,
    (case when v.yes_count is not null and v.no_count is not null then v.yes_count end)::integer as votes_for,
    (case when v.yes_count is not null and v.no_count is not null then v.no_count end)::integer  as votes_against,
    v.outcome_text::text                        as outcome_text,
    m.meeting_date::date                        as meeting_date,
    m.jurisdiction_name::text                   as jurisdiction_name,
    m.jurisdiction_id::text                     as jurisdiction_id,
    m.state_code::text                          as state_code,
    coalesce(nullif(trim(m.video_url), ''), nullif(trim(m.openpublica_url), ''))::text as video_url
from {{ ref('openpublica_meeting_vote') }} as v
inner join {{ ref('meeting_openpublica') }} as m on m.meeting_id = v.meeting_id
where (m.video_id is null or m.video_id not in (select video_id from youtube_videos))
  and m.state_code is not null
  and (
      coalesce(v.item_label, '') || ' ' || coalesce(v.outcome_text, '') ~* '{{ data_center_regex() }}'
      or v.openpublica_meeting_vote_id in (select openpublica_meeting_vote_id from linked)
  )
