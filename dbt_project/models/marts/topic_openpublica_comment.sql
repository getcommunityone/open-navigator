{{ config(materialized='table', tags=['meeting_comments', 'topics'],
    indexes=[{'columns': ['topic_id', 'state_code']}]) }}

/*
    topic_openpublica_comment (#2982): Open Publica's public comments tagged to every curated topic, so
    topic_place_comment and the topic map's public-comment counts include them next to YouTube rows (meeting_comment).

    GRAIN: one row per (openpublica_meeting_comment_id, topic_id) that:
      * is not from an official (is_official),
      * mentions a curated_topics keyword in its own comment_text (exact same word-bounded regex as
        int_meeting_comment__flags),
      * comes from a meeting we did NOT already read on YouTube for that topic (a public-comment row in
        meeting_comment with the same video_id and topic_id): a meeting in both sources is counted once, as YouTube.
    PK   : (openpublica_meeting_comment_id, topic_id)
    FK   : openpublica_meeting_comment_id -> openpublica_meeting_comment; topic_id -> curated_topics

    Privacy (AGENTS.md): no speaker and no comment text here; only what a count needs. School board meetings (#3011)
    and non-meeting recordings (#3009) are held out. Open Publica stays local: no 'serving' tag, matching
    data_center_openpublica_comment and openpublica_meeting_comment.
*/

with topics as (
    select
        topic_id::int as topic_id,
        '\y(' || string_agg(
            regexp_replace(lower(btrim(kw)), '([.^$*+?()\[\]{}|\\-])', '\\\1', 'g'), '|'
        ) || ')\y' as pattern
    from {{ ref('curated_topics') }}
    cross join lateral unnest(string_to_array(keywords, '|')) as kw
    where btrim(kw) <> ''
    group by topic_id
),

youtube_topic_videos as (
    select distinct
        mc.video_id,
        t.topic_id::int as topic_id
    from {{ ref('meeting_comment') }} as mc
    cross join lateral unnest(mc.topic_ids) as t(topic_id)
    where mc.video_id is not null
      and mc.is_public_comment
      and not coalesce(mc.possible_minor, false)
),

picked as (
    select
        c.openpublica_meeting_comment_id,
        tp.topic_id,
        c.meeting_id,
        c.side
    from {{ ref('openpublica_meeting_comment') }} as c
    inner join topics as tp
        on lower(c.comment_text) ~ tp.pattern
    where not coalesce(c.is_official, false)
      and c.comment_text is not null
)

select
    p.openpublica_meeting_comment_id::text                                              as openpublica_meeting_comment_id,
    p.topic_id::int                                                                     as topic_id,
    p.meeting_id::text                                                                  as meeting_id,
    mo.jurisdiction_id::text                                                            as jurisdiction_id,
    mo.state_code::text                                                                 as state_code,
    mo.state_name::text                                                                 as state,
    -- a date later than the load date is a wrong source date (#472): unknown is better than wrong
    (case when mo.meeting_date > current_date then null else mo.meeting_date end)::date as meeting_date,
    (case when p.side in ('for', 'against', 'concerns_only', 'asked_question') then p.side end)::text as side
from picked as p
inner join {{ ref('meeting_openpublica') }} as mo
    on mo.meeting_id = p.meeting_id
left join youtube_topic_videos as yt
    on (yt.video_id = mo.video_id or yt.video_id = 'openpublica:' || p.meeting_id)
   and yt.topic_id = p.topic_id
where yt.video_id is null
  -- #3011: a school board meeting is held out (AGENTS.md, minors and students).
  and not exists (
      select 1 from {{ ref('int_school_board_recording') }} as sb
      where sb.video_id = 'openpublica:' || p.meeting_id
         or (mo.video_id is not null and sb.video_id = mo.video_id)
  )
  -- #3009: its recording is not a meeting of a public body (a recap, news conference, ceremony or news programme).
  and not exists (
      select 1 from {{ ref('int_not_a_meeting_recording') }} as nm
      where mo.video_id is not null and nm.video_id = mo.video_id
  )
