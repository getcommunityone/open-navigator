{{ config(materialized='view', tags=['staging', 'news']) }}

/*
    Stories a person pasted from Google News on /admin/news-refresh (#3199), from bronze.bronze_news_paste_story.
    Grain: one row per paste_story_id (md5(topic | publisher | headline)). The place was matched by code rules in the
    admin API (ingestion.news.paste.match_place) against public.jurisdictions; null means state-level.
    title_key and publisher_key are the de-duplication keys news_story uses: lowercase letters and digits, single-spaced.
    The snippet stays here and in bronze; news_story serves headlines only.
*/

select
    s.paste_story_id::text                                                    as paste_story_id,
    s.paste_id::bigint                                                        as paste_id,
    s.topic_slug::text                                                        as topic_slug,
    upper(s.state_code)::text                                                 as state_code,
    nullif(btrim(s.publisher), '')::text                                      as publisher,
    btrim(s.title)::text                                                      as title,
    trim(regexp_replace(lower(s.title), '[^a-z0-9]+', ' ', 'g'))::text        as title_key,
    trim(regexp_replace(lower(coalesce(s.publisher, '')), '[^a-z0-9]+', ' ', 'g'))::text as publisher_key,
    nullif(btrim(s.snippet), '')::text                                        as snippet,
    s.story_at::timestamptz                                                   as story_at,
    s.story_at_precision::text                                                as story_at_precision,
    nullif(s.jurisdiction_id, '')::text                                       as jurisdiction_id,
    s.url::text                                                               as url,
    s.url_kind::text                                                          as url_kind,
    p.pasted_at::timestamptz                                                  as pasted_at,
    s.saved_at::timestamptz                                                   as saved_at
from {{ source('bronze', 'bronze_news_paste_story') }} as s
join {{ source('bronze', 'bronze_news_paste') }} as p on p.paste_id = s.paste_id
where nullif(btrim(s.title), '') is not null
