{{
    config(
        materialized='table',
        tags=['intermediate', 'meeting_body'],
        indexes=[{'columns': ['video_id'], 'unique': True}]
    )
}}

/*
    Recordings that are not a meeting of a public body (#3009): ONE place that says which videos are recaps, highlight
    reels, news conferences, ceremonies, speeches, episodes of a mayor's show or local news programmes, so the data
    center marts (and meeting_comment) stop counting them as meetings.

    GRAIN: one row per video_id (YouTube id) judged not a meeting; a recording that is a meeting has no row.
    PK   : video_id.

    Built from the meeting screen (stg_jev__video_meeting_kind, staging) and the recording's title
    (event_youtube_with_jurisdiction, or int_uncatalogued_recording, #2931), not from meeting_video_kind: that mart is downstream of
    data_center_meeting_mention, so reading it here would be a cycle.

    matched_by (first rule that fits):
      not_government  the screen says the video is not government at all (a news programme, a forum, a segment), and
                      the title does not say meeting / session / workshop (a news headline that says "hearing" is still news): a council meeting the screen
                      misread keeps its title word and stays a meeting.
      title           the screen says government_other (a press conference, ceremony, speech, interview-like video) and
                      the title says recap, highlights, news or press conference, ceremony, flag raising, state of the
                      city / county / community, mayor's minutes / take, an episode, or key moments.
      other_no_body   the screen says government_other and the title names no body or meeting at all (no meeting,
                      session, hearing, council, commission, board, committee, workshop, town hall or forum).
      recap_title     the title is a recap of a meeting ("City Council recap for April 6", "Council Highlights:
                      March 3 Edition", "Mayor's Minutes", "The Mayor's Take"), whatever the screen said (it called
                      some of these government_meeting).
      event_title     the title names a school or community event (a concert, recital, choir, band or music assembly, a
                      graduation, ceremony, parade, banquet, awards, celebration, tree lighting, students or graders) and
                      no meeting word (meeting, council, commission, board, committee, session, hearing, workshop,
                      trustees, selectboard, aldermen, supervisors, legislature, agenda, budget, planning, zoning, town
                      hall, forum, caucus), whatever the screen said (#4565: "WEMS Winter Concert Assembly" was served
                      as a recent meeting). A title with a meeting word stays a meeting: precision first.
*/

with youtube as (
    select distinct on (video_id)
        video_id,
        nullif(trim(title), '') as title
    from {{ ref('event_youtube_with_jurisdiction') }}
    where nullif(trim(video_id), '') is not null
    order by video_id, event_date desc nulls last
),

recordings as (
    select y.video_id, y.title, k.meeting_kind
    from (
        select video_id, title from youtube
        union all
        -- #2931: LocalView and vendor recordings that aren't in the YouTube catalog.
        select video_id, title from {{ ref('int_uncatalogued_recording') }}
    ) as y
    left join {{ ref('stg_jev__video_meeting_kind') }} as k on k.video_id = y.video_id
),

judged as (
    select
        r.*,
        case
            when r.meeting_kind = 'not_government'
             and coalesce(r.title, '') !~* '(meeting|session|workshop)'
                then 'not_government'
            when r.meeting_kind = 'government_other'
             and coalesce(r.title, '') ~* ('(recap|highlights?|news conference|press conference|press event|ceremony'
                    || '|flag raising|state of (the|our) (city|community|county|state)|mayor''?s (minutes|take)'
                    || '|\mepisode\M|key moments)')
                then 'title'
            when r.meeting_kind = 'government_other'
             and coalesce(r.title, '') !~* '(meeting|session|hearing|council|commission|board|committee|workshop|town hall|forum)'
                then 'other_no_body'
            when coalesce(r.title, '') ~* '(\mrecap\M|\mhighlights?\M.*\medition|mayor''?s minutes|mayor''?s take)'
                then 'recap_title'
            when coalesce(r.title, '') ~* '{{ event_title_regex() }}'
             and coalesce(r.title, '') !~* '{{ event_title_meeting_word_regex() }}'
                then 'event_title'
        end as matched_by
    from recordings as r
)

select
    video_id::text     as video_id,
    title::text        as title,
    meeting_kind::text as meeting_kind,
    matched_by::text   as matched_by
from judged
where matched_by is not null
