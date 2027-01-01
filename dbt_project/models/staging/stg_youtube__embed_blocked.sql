/*
    Staging (#6010): YouTube videos that can't be played on other sites, or are no longer on YouTube, by YouTube's Data API.
    GRAIN: one row per video_id. PK: video_id.
    media_url is archive.org's copy of the same recording (same YouTube video id, same length); null when it has none.
    Populated by ``python -m scrapers.youtube.check_reel_embeds`` into ``bronze.bronze_youtube_embed_check``.
    Never deletes any recording or transcript; ``reel`` plays the copy, or omits the clip.
    Builds empty when the bronze table does not exist yet.
*/

{%- set src = source('bronze', 'bronze_youtube_embed_check') -%}
{%- set src_exists = execute and adapter.get_relation(
        database=src.database, schema=src.schema, identifier=src.identifier) is not none -%}

{% if src_exists %}
select
    video_id::text                      as video_id,
    reason::text                        as reason,
    nullif(btrim(archive_url), '')::text as media_url,
    checked_at::timestamptz             as checked_at
from {{ src }}
where not embeddable
  and nullif(btrim(video_id), '') is not null
{% else %}
select
    null::text        as video_id,
    null::text        as reason,
    null::text        as media_url,
    null::timestamptz as checked_at
where false
{% endif %}
