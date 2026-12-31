/*
    Staging (#5785): YouTube video IDs confirmed unavailable (404 or 120x90 placeholder on i.ytimg.com).
    GRAIN: one row per video_id. PK: video_id.
    Populated by ``python -m scrapers.youtube.check_reel_thumbnails`` into ``bronze.bronze_youtube_video_check``.
    Never deletes any recording row or transcript; downstream serving models (``reel``) simply omit these IDs.
    Builds empty when the bronze table does not exist yet.
*/

{%- set src = source('bronze', 'bronze_youtube_video_check') -%}
{%- set src_exists = execute and adapter.get_relation(
        database=src.database, schema=src.schema, identifier=src.identifier) is not none -%}

{% if src_exists %}
select
    video_id::text           as video_id,
    http_status::integer     as http_status,
    reason::text             as reason,
    checked_at::timestamptz  as checked_at
from {{ src }}
where gone
  and nullif(trim(video_id), '') is not null
{% else %}
select
    null::text as video_id,
    null::integer as http_status,
    null::text as reason,
    null::timestamptz as checked_at
where false
{% endif %}
