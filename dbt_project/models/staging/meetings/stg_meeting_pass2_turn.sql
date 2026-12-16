{{ config(materialized='view') }}

/*
    Staging (#3076): the transcript turns Pass 2 read, typed. One row per (video_id, transcript_id, turn_id). turn_id is
    the T1, T2 ... number Pass 2 gave each turn in time order, so a side's or a flag's turn_id joins straight to it.
    Heard names are whole here; the marts apply the privacy rules.

    speaker_name (#3459): the name Pass 2 gave the speaker (speaker_name_source 'read'). When Pass 2 left it empty on a
    turn that is not an official's or staff member's, a name the speaker says themselves ("my name is Pam Gandy", "my
    name's ...", two or three capitalised words) fills it, across that speaker's unbroken run of turns at the mic, only
    when the run holds exactly one such name (speaker_name_source 'own_words'). Not across a whole speaker label:
    residents often share a label, and that would add 5 of 271 Alabama speakers at the risk of a wrong name. Officials and staff are never named this
    way. The marts still serve a private person as "First L." and cut the full name from quotes.

    speaker_meeting_label (#3396): the meeting-wide label (S1, S2 ...) the text-cue stitch gave this turn's slice label
    (s1:S1, s3:S3 ...), from names heard and roles only, never voice. Null when the transcript has no speaker map.
*/

with base as (
    select
        t.video_id::text         as video_id,
        t.transcript_id::text    as transcript_id,
        t.turn_id::text          as turn_id,
        t.turn_no::integer       as turn_no,
        t.speaker_label::text    as speaker_label,
        t.role::text             as role,
        nullif(trim(t.speaker_name::text), '') as read_name,
        t.start_seconds::integer as start_seconds,
        t.turn_text::text        as turn_text,
        nullif(trim(t.speaker_meeting_label::text), '') as speaker_meeting_label,
        t.loaded_at              as loaded_at
    from {{ source('bronze', 'bronze_meeting_pass2_turn') }} as t
),

own as (
    select
        b.*,
        case
            when coalesce(lower(b.role), '') not in ('official', 'staff') then
                substring(
                    b.turn_text
                    from '(?:[Mm]y name is|[Mm]y name''s)[[:space:]]+([A-Z][a-zA-Z''’-]+(?:[[:space:]]+(?:[A-Z]\.[[:space:]]*)?[A-Z][a-zA-Z''’-]+){1,2})'
                )
        end                                                          as said_name_raw,
        b.turn_no - row_number() over (
            partition by b.video_id, b.transcript_id, coalesce(b.speaker_label, '?') order by b.turn_no
        )                                                            as run_no
    from base as b
),

said as (
    select
        o.*,
        -- a capitalised word that starts the next sentence is not part of the name ("Pam Gandy And I ...")
        nullif(trim(regexp_replace(
            coalesce(o.said_name_raw, ''),
            '[[:space:]]+(And|I|The|From|With|At|In|On|Of|My|We|Our|To|Live|Living|Here|Resident)$', ''
        )), '')                                                      as said_name
    from own as o
),

run_name as (
    select
        s.*,
        case
            when min(s.said_name) over w = max(s.said_name) over w then max(s.said_name) over w
        end                                                          as run_said_name
    from said as s
    window w as (partition by s.video_id, s.transcript_id, coalesce(s.speaker_label, '?'), s.run_no)
)

select
    video_id,
    transcript_id,
    turn_id,
    turn_no,
    speaker_label,
    role,
    coalesce(
        read_name,
        case
            when coalesce(lower(role), '') not in ('official', 'staff') and run_said_name ~ '^\S+\s+\S+' then run_said_name
        end
    )::text                                                          as speaker_name,
    case
        when read_name is not null then 'read'
        when coalesce(lower(role), '') not in ('official', 'staff') and run_said_name ~ '^\S+\s+\S+' then 'own_words'
    end::text                                                        as speaker_name_source,
    start_seconds,
    turn_text,
    speaker_meeting_label,
    loaded_at
from run_name
