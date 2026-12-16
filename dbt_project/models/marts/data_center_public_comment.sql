{{ config(materialized='table', tags=['marts', 'data_centers', 'serving', 'sentiment']) }}

/*
    The public comments behind data_center_meeting_position (#930), so every count links to
    the speaker's own words and the moment in the recording. Grain: one row per public
    comment that int_data_center__public_comment counts as about a data center item (the
    rule and its known misses are written there).

    quote is public_comment.stance_evidence, verbatim (25 words or fewer); null when the
    extraction kept none. decision_headline names the item the comment is on (a contested
    decision or an uncontested item, #932), so a quote that doesn't itself say "data center"
    still shows why it is here; null for general public comment.
    is_counted: the one row counted for the speaker in that meeting.
    stance_bucket is the side on data centers, not on the agenda item (#3748). On an item
    that restricts data centers, for or against is kept only when the quote itself says
    that side; praise for the rule is null, and the card shows no side.
    speaker_id is an opaque key (#3003): md5 of the meeting and the extraction's slug, which is the
    full name heard ("john_smith_resident"). It tells two people apart within a meeting (John Smith
    and John Stevens, both "John S.", are two keys) without serving the surname; the slug itself stays
    in int_data_center__public_comment and only speaker_display_name ("First L.") is shown.
    Design: web_docs/docs/development/data-center-who-spoke-up.md
*/

select
    c.public_comment_id::text                                   as public_comment_id,
    p.data_center_meeting_position_id::text                     as data_center_meeting_position_id,
    c.event_meeting_id::integer                                 as event_meeting_id,
    c.event_decision_id::text                                   as event_decision_id,
    c.decision_headline::text                                   as decision_headline,
    c.match_basis::text                                         as match_basis,
    md5(c.event_meeting_id::text || '|speaker|' || c.speaker_id)::text as speaker_id,
    c.speaker_role::text                                        as speaker_role,
    {{ speaker_display_name('c.speaker_id', 'c.speaker_role') }}::text  as speaker_display_name,
    {{ data_center_side_on_centers('c.stance_bucket', 'c.decision_headline', 'c.stance_evidence') }}::text as stance_bucket,
    c.stance_evidence::text                                     as quote,
    c.is_counted::boolean                                       as is_counted,
    coalesce(c.timestamp_start_seconds, mo.transcript_start_seconds)::numeric(12, 3) as start_seconds,
    case
        when c.timestamp_start_seconds is not null then 'analysis'
        when mo.transcript_start_seconds is not null then 'transcript_match'
    end::text                                                   as start_basis,
    p.video_id::text                                            as video_id,
    ('https://www.youtube.com/watch?v=' || p.video_id)::text    as video_url,
    p.meeting_date::date                                        as meeting_date,
    p.jurisdiction_name::text                                   as jurisdiction_name,
    p.state_code::text                                          as state_code,
    p.state::text                                               as state
from {{ ref('int_data_center__public_comment') }} as c
inner join {{ ref('data_center_meeting_position') }} as p on p.event_meeting_id = c.event_meeting_id
-- a matched time is used only when it was found in the recording this row links to (video_id)
left join {{ ref('int_data_center__public_comment_moment') }} as mo
    on mo.public_comment_id = c.public_comment_id
   and mo.video_id = nullif(trim(p.video_id), '')
