{{ config(materialized='view', tags=['intermediate', 'legislation', 'topic']) }}

/*
    int_topic_bill_match_hash (#2698) — one row per curated topic, fingerprinting every seed input that
    determines whether a bill matches that topic in int_topic_bill_match:
      - curated_topics.keywords
      - topic_legislation_scope.drop_keywords, require_pattern, exclude_pattern
      - topic_legislation_scope global '*' exclude_pattern

    When any of those inputs change, topic_match_hash changes and int_topic_bill_match re-scans all state bills
    for the affected topic(s) without re-scanning unchanged topics.
*/

select
    t.topic_id::integer                                             as topic_id,
    t.query_id::text                                                as topic_query_id,
    md5(
        t.topic_id::text
        || '|' || coalesce(t.keywords, '')
        || '|' || coalesce(sc.drop_keywords, '')
        || '|' || coalesce(sc.require_pattern, '')
        || '|' || coalesce(sc.exclude_pattern, '')
        || '|' || coalesce(g.exclude_pattern, '')
    )::text                                                         as topic_match_hash
from {{ ref('curated_topics') }} t
left join {{ ref('topic_legislation_scope') }} sc on sc.topic_query_id = t.query_id
left join {{ ref('topic_legislation_scope') }} g on g.topic_query_id = '*'
