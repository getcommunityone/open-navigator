-- #3036: topic_place_reading is topic_meeting_reading added up per place, count for count. A period on a topic map is
-- a sum of meetings here, so "all time" must be the place table's number and nothing else. Also: a meeting's public
-- comments are its five groups added up, and only a confirmed meeting has any.
with rolled as (
    select
        topic_slug, state_code, place_key,
        count(*) filter (where discussion = 'confirmed')::integer                            as discussion_meetings,
        count(*) filter (where discussion = 'confirmed' and source = 'youtube')::integer     as discussion_meetings_youtube,
        count(*) filter (where discussion = 'confirmed' and source = 'openpublica')::integer as discussion_meetings_openpublica,
        count(*) filter (where discussion = 'unclear')::integer                              as meetings_unclear,
        count(*) filter (where public_comments > 0)::integer                                 as meetings_with_public_comment,
        sum(public_comments)::integer                    as public_comments,
        sum(comments_for)::integer                       as comments_for,
        sum(comments_against)::integer                   as comments_against,
        sum(comments_question)::integer                  as comments_question,
        sum(comments_neutral)::integer                   as comments_neutral,
        sum(comments_unclear)::integer                   as comments_unclear,
        sum(public_questions)::integer                   as public_questions,
        sum(passages_role_unknown_or_official)::integer  as passages_role_unknown_or_official,
        sum(summary_comments)::integer                   as summary_comments,
        sum(summary_for)::integer                        as summary_for,
        sum(summary_against)::integer                    as summary_against,
        sum(summary_neutral)::integer                    as summary_neutral,
        sum(summary_unclear)::integer                    as summary_unclear,
        min(meeting_date) filter (where discussion = 'confirmed') as first_meeting_date,
        max(meeting_date) filter (where discussion = 'confirmed') as last_meeting_date
    from {{ ref('topic_meeting_reading') }}
    group by 1, 2, 3
)

select 'place and its meetings disagree' as problem, coalesce(p.topic_slug, r.topic_slug) as topic_slug,
       coalesce(p.state_code, r.state_code) as state_code, coalesce(p.place_key, r.place_key) as place_or_meeting
from {{ ref('topic_place_reading') }} as p
full outer join rolled as r
    on r.topic_slug = p.topic_slug and r.state_code = p.state_code and r.place_key = p.place_key
where p.topic_slug is null or r.topic_slug is null
   or (p.discussion_meetings, p.discussion_meetings_youtube, p.discussion_meetings_openpublica, p.meetings_unclear,
       p.meetings_with_public_comment, p.public_comments, p.comments_for, p.comments_against, p.comments_question,
       p.comments_neutral, p.comments_unclear, p.public_questions, p.passages_role_unknown_or_official,
       p.summary_comments, p.summary_for, p.summary_against, p.summary_neutral, p.summary_unclear)
      is distinct from
      (r.discussion_meetings, r.discussion_meetings_youtube, r.discussion_meetings_openpublica, r.meetings_unclear,
       r.meetings_with_public_comment, r.public_comments, r.comments_for, r.comments_against, r.comments_question,
       r.comments_neutral, r.comments_unclear, r.public_questions, r.passages_role_unknown_or_official,
       r.summary_comments, r.summary_for, r.summary_against, r.summary_neutral, r.summary_unclear)
   or p.first_meeting_date is distinct from r.first_meeting_date
   or p.last_meeting_date is distinct from r.last_meeting_date
union all
select 'groups do not add up', topic_slug, state_code, video_id
from {{ ref('topic_meeting_reading') }}
where public_comments <> comments_for + comments_against + comments_question + comments_neutral + comments_unclear
union all
select 'comments on a meeting that is not confirmed', topic_slug, state_code, video_id
from {{ ref('topic_meeting_reading') }}
where discussion <> 'confirmed' and public_comments + summary_comments + passages_role_unknown_or_official > 0
union all
select 'unplaced meeting has a county', topic_slug, state_code, video_id
from {{ ref('topic_meeting_reading') }}
where place_key = 'unplaced' and (county_geoid is not null or jurisdiction_id is not null)
