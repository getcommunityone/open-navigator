{{ config(materialized='view', tags=['staging', 'news']) }}

/*
    News and podcast items landed by ingestion.news (#1672, #1784), from bronze.bronze_news_item.
    Grain: one row per news_item_id (md5(source | url)).

    The feed's own fields are read out of raw here, once, so no later model touches the JSON:
      places           jsonb array of {name, type, adm1, adm2, feature_id} (GDELT GKG locations)
      topic_query_ids  text[] of curated_topics.query_id the story was fetched for
      organizations    jsonb array, kept for later steps
    story_at is when the story was published, else when we first saw it.
    archive_url: the Internet Archive's saved copy of the homepage that listed the story (ia_local_news, #4916).
    No person names are read from the stories.
*/

select
    news_item_id::text                                            as news_item_id,
    source::text                                                  as source,
    media_type::text                                              as media_type,
    outlet_key::text                                              as outlet_key,
    url::text                                                     as url,
    nullif(btrim(title), '')::text                                as title,
    publisher::text                                               as publisher,
    published_at::timestamptz                                     as published_at,
    coalesce(published_at, first_seen_at)::timestamptz            as story_at,
    snippet::text                                                 as snippet,
    language::text                                                as language,
    audio_url::text                                               as audio_url,
    transcript_url::text                                          as transcript_url,
    case when jsonb_typeof(raw -> 'places') = 'array'
         then raw -> 'places' else '[]'::jsonb end                as places,
    case when jsonb_typeof(raw -> 'organizations') = 'array'
         then raw -> 'organizations' else '[]'::jsonb end         as organizations,
    case when jsonb_typeof(raw -> 'topic_query_ids') = 'array'
         then array(select jsonb_array_elements_text(raw -> 'topic_query_ids'))
         else array[]::text[] end                                 as topic_query_ids,
    nullif(raw ->> 'wayback_url', '')::text                       as archive_url,
    nullif(btrim(raw ->> 'author'), '')::text                     as author,
    first_seen_at::timestamptz                                    as first_seen_at,
    last_seen_at::timestamptz                                     as last_seen_at
from {{ source('bronze', 'bronze_news_item') }}
