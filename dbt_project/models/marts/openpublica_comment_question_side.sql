/*
    openpublica_comment_question_side (#3933): which side an Open Publica resident comment takes on a topic's OWN
    questions, read by Claude Haiku (llm.claude.openpublica_question_side). openpublica_meeting_comment.side is about the
    agenda item, so it can't be counted for a question; this can.

    GRAIN: one row per comment and question, the newest prompt version. Every question a comment was asked about has a
      row, side 'none' included, so a meeting whose comments were read can be told from one that wasn't.
    PK : openpublica_comment_question_side_id = md5(openpublica_meeting_comment_id|proposition_slug)
    FK : openpublica_meeting_comment_id -> openpublica_meeting_comment; proposition_slug -> topic_question;
         meeting_id -> meeting_openpublica

    LEFT OUT: a meeting already read in full (meeting_reading, by recording, or by government and date), so it is counted
      once; a school board meeting (AGENTS.md, minors and students); a recording that isn't a public body's meeting.

    A comment can cover several speakers ('mixed' when they disagree), so counts of these rows are comments, not people.

    Privacy (AGENTS.md): no speaker, no comment text and no evidence here; only what a count needs.
*/

with answer as (
    select b.*
    from (
        select
            *,
            row_number() over (
                partition by openpublica_meeting_comment_id, proposition_slug
                order by classified_at desc, prompt_version desc
            ) as rn
        from {{ source('bronze', 'bronze_openpublica_comment_question_side') }}
    ) as b
    where b.rn = 1
),

read_meeting as (
    select
        mr.video_id,
        mr.jurisdiction_id,
        coalesce(msm.meeting_date, rm.meeting_date) as meeting_date
    from {{ ref('meeting_reading') }} as mr
    left join {{ ref('meeting_source_map') }} as msm on msm.source_id = mr.video_id
    left join {{ ref('int_recorded_meeting') }} as rm on rm.video_id = mr.video_id
    where mr.is_public_meeting is not false
)

select
    md5(a.openpublica_meeting_comment_id || '|' || a.proposition_slug)::text as openpublica_comment_question_side_id,
    a.openpublica_meeting_comment_id::text                                   as openpublica_meeting_comment_id,
    a.proposition_slug::text                                                 as proposition_slug,
    q.topic_id::integer                                                      as topic_id,
    c.meeting_id::text                                                       as meeting_id,
    -- the id topic_transcript_link knows the meeting by: our own recording's when that is linked, else Open Publica's
    (case
        when exists (
            select 1 from {{ ref('topic_transcript_link') }} as l
            where l.video_id = m.video_id and l.topic_id = q.topic_id
        ) then m.video_id
        else 'openpublica:' || c.meeting_id
    end)::text                                                               as video_id,
    m.jurisdiction_id::text                                                  as jurisdiction_id,
    m.state_code::text                                                       as state_code,
    m.state_name::text                                                       as state,
    m.meeting_date::date                                                     as meeting_date,
    a.speaker_kind::text                                                     as speaker_kind,
    a.side::text                                                             as side,
    a.prompt_version::text                                                   as prompt_version,
    a.classified_at::timestamptz                                             as classified_at
from answer as a
inner join {{ ref('openpublica_meeting_comment') }} as c
    on c.openpublica_meeting_comment_id = a.openpublica_meeting_comment_id
inner join {{ ref('meeting_openpublica') }} as m on m.meeting_id = c.meeting_id
inner join {{ ref('topic_question') }} as q on q.proposition_slug = a.proposition_slug
where not exists (
    select 1 from read_meeting as r
    where r.video_id = 'openpublica:' || c.meeting_id
       or r.video_id = m.video_id
       or (r.jurisdiction_id = m.jurisdiction_id and r.meeting_date = m.meeting_date)
)
  and not exists (
    select 1 from {{ ref('int_school_board_recording') }} as s
    where s.video_id in ('openpublica:' || c.meeting_id, m.video_id)
)
  and not exists (
    select 1 from {{ ref('int_not_a_meeting_recording') }} as n where n.video_id = m.video_id
)
