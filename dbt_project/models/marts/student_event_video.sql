{{ config(materialized='table', tags=['marts', 'topics', 'serving', 'privacy']) }}

/*
    Recordings whose title marks a student event (#2021): a banquet, graduation, commencement, awards night, honors
    night, senior night, signing day, prom, pep rally ... Grain: one row per video_id. The API keeps these out of every
    served topic passage and topic count (AGENTS.md, "Minors and students": a student named at a school event is never
    quoted), because such a recording is a ceremony, not a governing-body meeting, and its passages name children.

    The rule is the title pattern in core_lib.privacy.student_passages (STUDENT_EVENT_WORDS_RE, minus any title that also
    names a board, council, commission, committee, meeting or session: a meeting with a recognition item is not a student
    event, its passages are handled by the school-district given-name rule at serve time). A test in
    tests/test_student_passages.py fails when this file and that module drift.

    Read-only over topic_transcript_link: it never rebuilds it (protected, bronze-rebuild-plan-2026-11-30). Build with `dbt run --select student_event_video` only.
*/

with titles as (
    select video_id::text as video_id, event_title::text as title from {{ ref('topic_transcript_link') }}
    where video_id is not null and event_title is not null
    union
    -- The titles data_center_meeting_mention takes, read from its sources (#3010): that model leaves out copies of a
    -- meeting, and which videos are copies depends on int_recorded_meeting, which reads this one.
    select video_id::text, title::text from {{ ref('event_youtube_with_jurisdiction') }}
    where title is not null and video_id in (select video_id from {{ ref('int_data_center_transcript__passage') }})
    union
    select video_id::text, event_title::text from {{ ref('event_documents') }}
    where document_type = 'transcript' and event_title is not null and video_id in (select video_id from {{ ref('int_data_center_transcript__passage') }})
    union
    select 'openpublica:' || meeting_id, title::text from {{ ref('meeting_openpublica') }}
    where title is not null and meeting_id in (select meeting_id from {{ ref('int_data_center_openpublica__passage') }})
),

marked as (
    select
        video_id,
        (regexp_match(title, '\y(banquets?|graduations?|commencements?|awards|recognitions?\s+(?:ceremony|night|banquet|assembly)|senior\s+night|honor\s+roll|honors?\s+night|scholarships?\s+(?:night|awards?|banquet)|signing\s+day|student\s+(?:showcase|celebration)|prom|pep\s+rally)\y', 'i'))[1] as matched
    from titles
    where title ~* '\y(banquets?|graduations?|commencements?|awards|recognitions?\s+(?:ceremony|night|banquet|assembly)|senior\s+night|honor\s+roll|honors?\s+night|scholarships?\s+(?:night|awards?|banquet)|signing\s+day|student\s+(?:showcase|celebration)|prom|pep\s+rally)\y'
      and title !~* '\y(council|commission|committee|board|boe|meeting|session)\y'
)

select
    video_id,
    ('title says a student event: ' || lower(min(matched)))::text as reason
from marked
group by video_id
