{{ config(materialized='view', tags=['staging', 'news']) }}

/*
    The news stories a person added to one town by hand (#5796, ingestion.news.add_place_story), from
    bronze.bronze_news_item where source = 'place_pick'. Grain: one row per news_item_id.
    jurisdiction_id is the town the person named. A row that names no town is left out.
*/

select
    news_item_id::text                              as news_item_id,
    raw ->> 'jurisdiction_id'                       as jurisdiction_id,
    url::text                                       as url,
    nullif(btrim(title), '')::text                  as title,
    publisher::text                                 as publisher,
    published_at::timestamptz                       as published_at
from {{ source('bronze', 'bronze_news_item') }}
where source = 'place_pick'
  and nullif(raw ->> 'jurisdiction_id', '') is not null
