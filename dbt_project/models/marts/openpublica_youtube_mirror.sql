/*
    public.openpublica_youtube_mirror — Open Publica meetings whose archive.org video is a copy of a YouTube video
    (#3120, plan #3118, web_docs/docs/development/diarization-rollout.md).

    GRAIN: one row per Open Publica meeting_id whose video_url is an archive.org file and that has a YouTube id.

    Those meetings run the standard YouTube-URL Pass 1 (diarization_route = 'youtube_url') instead of downloading the
    archive.org copy. The YouTube id comes from, in order:
      source_url        the loader's own parse of Open Publica's source_url (meeting_openpublica.video_id), when set;
      archive_file_name the archive.org file name, when it is an 11-character YouTube id with a media extension
                        (https://archive.org/download/<item>/<id>.mp4). The name must hold an upper-case letter, '-'
                        or '_', so a plain name such as council2024.mp4 is never read as an id; a real id with none of
                        them (about 1 in 400) is left to the archive.org audio route.
    A file name can still look like an id by chance; a video that turns out private or gone falls back to the
    archive.org audio route at read time, so a wrong match costs one failed request, never a wrong transcript.

    in_our_archive is true when that YouTube video is already one of our meetings (event_meeting.video_id).

    PK : meeting_id
    FK : meeting_id -> meeting_openpublica
*/

with

op as (
    select meeting_id, video_id, video_url
    from {{ ref('meeting_openpublica') }}
    where video_url ~* '^https?://(www\.)?archive\.org/(download|details)/'
),

parsed as (
    select
        meeting_id,
        video_id                                                         as source_video_id,
        video_url,
        substring(video_url from '(?i)^https?://(?:www\.)?archive\.org/(?:download|details)/([^/?#]+)') as archive_identifier,
        substring(
            video_url
            from '(?i)/([A-Za-z0-9_-]{11})\.(?:mp4|webm|mkv|mov|mp3|m4a|ogg|ogv|opus)(?:[?#].*)?$'
        )                                                                as file_name_id
    from op
),

picked as (
    select
        meeting_id,
        video_url,
        archive_identifier,
        case
            when source_video_id ~ '^[A-Za-z0-9_-]{11}$' then source_video_id
            when file_name_id ~ '[A-Z_-]' then file_name_id
        end                                                              as video_id,
        case
            when source_video_id ~ '^[A-Za-z0-9_-]{11}$' then 'source_url'
            when file_name_id ~ '[A-Z_-]' then 'archive_file_name'
        end                                                              as match_basis
    from parsed
),

ours as (
    select distinct video_id
    from {{ ref('event_meeting') }}
    where video_id is not null
)

select
    p.meeting_id::text                      as meeting_id,
    p.video_id::text                        as video_id,
    p.match_basis::text                     as match_basis,
    p.archive_identifier::text              as archive_identifier,
    p.video_url::text                       as video_url,
    (o.video_id is not null)::boolean       as in_our_archive
from picked p
left join ours o on o.video_id = p.video_id
where p.video_id is not null
