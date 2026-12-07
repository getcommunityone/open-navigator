{{ config(materialized='table', tags=['marts', 'conference']) }}

/*
    conference_topic_link (#2181): every CoC Alliance conference is a homelessness and housing conference by
    the source's own list, so each links to topic 100018 (homelessness-and-shelters), match_basis 'source_list'.
*/

select
    conference_id,
    100018::integer      as topic_id,
    'source_list'::text  as match_basis
from {{ ref('conference') }}
