/*
    data_center_place_reading (#3006): the data center map's numbers per government, from the unit readings.

    GRAIN: one row per state_code + place_key. place_key is a jurisdiction_id, or 'unplaced' for the state's meetings
           that match no county (kept out of every county total, never guessed into one).
    PK : (state_code, place_key)
    FK : jurisdiction_id -> jurisdictions (null on the unplaced row)

    Two separate counts, never added together:
      discussion_meetings  meetings where data centers came up (Jev confirms a unit is about data center facilities)
      public_comments      comments by members of the public about data centers, with their groups
                           (comments_for + comments_against + comments_question + comments_neutral + comments_unclear)
    And one line of its own: summary_comments, the comments reported in Open Publica's AI summary. A summary is not a
    transcript, so these are never part of public_comments.

    A meeting found on YouTube and in Open Publica, or on two YouTube channels, is one meeting (the builder marks the
    other record duplicate). School boards, student events, other states' recordings and non-meetings are not here.
    meetings_unclear counts read meetings where it is not established that data centers came up: they are left out of
    discussion_meetings.

    #3025: the counting lives in topic_place_reading, which holds every topic; this is its data center rows.
*/

select
    r.state_code,
    r.state,
    r.place_key,
    r.jurisdiction_id,
    r.jurisdiction_name,
    r.jurisdiction_type,
    r.county_geoid,
    r.discussion_meetings,
    r.discussion_meetings_youtube,
    r.discussion_meetings_openpublica,
    r.meetings_unclear,
    r.meetings_with_public_comment,
    r.public_comments,
    r.comments_for,
    r.comments_against,
    r.comments_question,
    r.comments_neutral,
    r.comments_unclear,
    r.public_questions,
    r.passages_role_unknown_or_official,
    r.summary_comments,
    r.summary_for,
    r.summary_against,
    r.summary_neutral,
    r.summary_unclear,
    r.first_meeting_date,
    r.last_meeting_date,
    r.last_read_at
from {{ ref('topic_place_reading') }} as r
where r.topic_slug = 'data-centers'
