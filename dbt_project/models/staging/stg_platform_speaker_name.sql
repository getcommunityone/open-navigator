{{ config(materialized='view', tags=['staging', 'meetings', 'platform_meetings', 'transcripts']) }}

/*
staging.stg_platform_speaker_name — the names our free rules gave the lettered voices of a platform's transcript (#5903).
Grain: one row per (platform, meeting_uid, speaker_label), current names only.

PRIVACY: full names stop here. Only the display form goes on: the agenda's full name for an official or staff member
whose name is on that meeting's own agenda, "First L." for everyone else, and nothing when only a surname is known.

SOURCE: bronze.bronze_platform_speaker_name (llm.platform_speakers.run).
*/

select
    md5(platform || '|' || meeting_uid)                     as platform_meeting_id,
    platform::text                                          as platform,
    meeting_uid::text                                       as meeting_uid,
    speaker_label::text                                     as speaker_label,
    case
        when official_name is not null and official_title ~* '(manager|administrator|clerk|attorney|treasurer|solicitor|engineer|planner|secretary)' then 'staff'
        when official_name is not null then 'official'
        when speaker_role = 'public' then 'public'
        else 'unknown'
    end::text                                               as speaker_role,
    case
        when official_name is not null then official_name
        when nullif(btrim(first_name), '') is not null and nullif(btrim(last_name), '') is not null
            then btrim(first_name) || ' ' || upper(left(btrim(last_name), 1)) || '.'
    end::text                                               as speaker_display_name,
    official_title::text                                    as speaker_title,
    name_basis::text                                        as name_basis,
    first_heard_second::integer                             as first_heard_second,
    word_count::integer                                     as word_count,
    named_at::timestamptz                                   as named_at
from {{ source('bronze', 'bronze_platform_speaker_name') }}
where is_current
