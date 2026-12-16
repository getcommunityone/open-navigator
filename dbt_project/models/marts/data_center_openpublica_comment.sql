/*
    data_center_openpublica_comment (#2980): Open Publica's public comments on a data center item, so the story's and
    the map's public-comment counts include them next to the YouTube ones (data_center_comment).

    GRAIN: one row per openpublica_meeting_comment that
      * is not from an official (is_official), and
      * says a data center word itself, or is linked to a vote whose outcome does (data_center_regex), the same
        selection data_center_meeting_position uses for its Open Publica speakers (#2904);
      * comes from a meeting we did NOT already read on YouTube (a data center passage in
        int_data_center_transcript__passage, as the map's meeting set uses, or a data_center_comment row): a recording
        in both sources is counted once, as its YouTube reading.
    PK : data_center_openpublica_comment_id (= openpublica_meeting_comment_id)
    FK : meeting_id -> meeting_openpublica

    side (#4040): the comment's side on data centers where Claude read it against the data-centers questions
    (int_openpublica_comment__data_center_side), else the side on the item (openpublica_side_on_centers).

    Privacy (AGENTS.md): no speaker and no comment text here; only what a count needs. Open Publica stays local: this
    model has no 'serving' tag, like openpublica_meeting_comment.
*/

{%- set dc_regex = data_center_regex() %}

-- The same count-once rule as the map's meeting set (int_data_center_openpublica__passage): a meeting whose YouTube
-- recording we read for data centers stays a YouTube meeting, whether or not it has YouTube comment rows.
with youtube_videos as (
    select video_id from {{ ref('int_data_center_transcript__passage') }} where video_id is not null
    union
    select video_id from {{ ref('data_center_comment') }} where video_id is not null
),

picked as (
    select
        c.openpublica_meeting_comment_id,
        c.meeting_id,
        {{ openpublica_side_on_centers('c.side', 'ds') }} as side,
        (case when c.comment_text ~* '{{ dc_regex }}' then 'comment' else 'vote' end) as match_basis
    from {{ ref('openpublica_meeting_comment') }} as c
    left join {{ ref('openpublica_meeting_vote') }} as v on v.openpublica_meeting_vote_id = c.openpublica_meeting_vote_id
    left join {{ ref('int_openpublica_comment__data_center_side') }} as ds
        on ds.openpublica_meeting_comment_id = c.openpublica_meeting_comment_id
    where not coalesce(c.is_official, false)
      and (c.comment_text ~* '{{ dc_regex }}' or v.outcome_text ~* '{{ dc_regex }}')
)

select
    p.openpublica_meeting_comment_id::text                                          as data_center_openpublica_comment_id,
    p.meeting_id::text                                                               as meeting_id,
    mo.jurisdiction_id::text                                                         as jurisdiction_id,
    mo.jurisdiction_name::text                                                       as jurisdiction_name,
    mo.state_code::text                                                              as state_code,
    mo.state_name::text                                                              as state,
    -- a date later than the load date is a wrong source date (#472): unknown is better than wrong
    (case when mo.meeting_date > current_date then null else mo.meeting_date end)::date as meeting_date,
    (case when p.side in ('for', 'against', 'concerns_only', 'asked_question') then p.side end)::text as side,  -- #2991
    p.match_basis::text                                                              as match_basis
from picked as p
inner join {{ ref('meeting_openpublica') }} as mo on mo.meeting_id = p.meeting_id
where (mo.video_id is null or mo.video_id not in (select video_id from youtube_videos))
  -- #3011: a school board meeting is held out (AGENTS.md, minors and students).
  and 'openpublica:' || p.meeting_id not in (select video_id from {{ ref('int_school_board_recording') }})
  and (mo.video_id is null or mo.video_id not in (select video_id from {{ ref('int_school_board_recording') }}))
  -- #3009: its recording is not a meeting of a public body (a recap, news conference, ceremony or news programme).
  and (mo.video_id is null or mo.video_id not in (select video_id from {{ ref('int_not_a_meeting_recording') }}))
