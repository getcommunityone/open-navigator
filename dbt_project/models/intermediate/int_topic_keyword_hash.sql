{{ config(materialized='table', tags=['intermediate', 'topic', 'keyword-fts']) }}

/*
int_topic_keyword_hash (#2510): a fingerprint of each topic's keyword phrases and link rule.

One row per topic. `topic_keyword_hash` is an md5 of the topic's phrases (sorted) and its minimum phrase hits
(curated_topic_link_rule, #2447). int_transcript_keyword_topic stores the hash on every link; when a topic's phrases or
rule change, the hashes differ and the next incremental run re-scans that topic across every transcript (and its
post-hook removes the topic's old links). Built every run; a few hundred rows.
*/

with

phrase as (
    select
        t.topic_id,
        t.source as topic_source,
        trim(kw.elem) as keyword
    from {{ ref('civicsearch_topic') }} t
    cross join lateral jsonb_array_elements_text(t.keyword_stats) as kw(elem)
    where nullif(trim(kw.elem), '') is not null
),

rule as (
    select t.topic_id, r.min_phrase_hits
    from {{ ref('curated_topic_link_rule') }} r
    join {{ ref('civicsearch_topic') }} t on t.query_id = r.query_id
)

select
    p.topic_id::text as topic_id,
    md5(
        max(p.topic_source) || '|' || coalesce(max(r.min_phrase_hits)::text, '') || '|'
        || string_agg(p.keyword, '|' order by p.keyword)
    )::text as topic_keyword_hash
from phrase p
left join rule r on r.topic_id = p.topic_id
group by p.topic_id
