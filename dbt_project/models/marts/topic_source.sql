{{ config(materialized='table', tags=['marts', 'curated', 'short_term_rentals']) }}

/*
    Hand-verified news stories and official pages for a topic and a place (#2205; from the curated_topic_source seed), beside (not inside) the topic's
    feed news. Gold only. Deliberately NOT unioned into news_item / news_item_jurisdiction / news_story, which the
    news pipeline owns; a reader joins this table on topic_id and jurisdiction_id.

    GRAIN: one row per url. Today 4 news and 7 official pages on short-term rentals (topic 100003) for Bellingham,
    Pullman, Pasco, Seattle, Mason County and Shoreline, Washington.

    PK : url
    FK : jurisdiction_id -> jurisdictions; topic_id -> civicsearch_topic
*/

select
    s.url::text                 as url,
    s.title::text               as title,
    s.outlet::text              as outlet,
    s.published_date::date      as published_date,
    s.kind::text                as kind,
    s.topic_slug::text          as topic_slug,
    s.topic_id::integer         as topic_id,
    s.jurisdiction_id::text     as jurisdiction_id,
    j.state_code::text          as state_code,
    j.state_name::text          as state,
    s.added_on::date            as added_on,
    s.note::text                as note
from {{ ref('stg_curated_topic_source') }} as s
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = s.jurisdiction_id
