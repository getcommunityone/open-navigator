{{
    config(
        materialized='table',
        on_schema_change='fail',
        indexes=[{'columns': ["topic_id"], 'type': 'btree'}],
        tags=['marts', 'ballot_measures', 'topic', 'serving'],
        contract={'enforced': true}
    )
}}

/*
public.ballot_measure_topic_link - curated TOPIC <-> statewide ballot measure (#2105).

Same curated-keyword rule as topic_transcript_link: the curated_topics seed's
keyword phrases (civicsearch_topic.source = 'curated'), matched as case-insensitive
word-STARTS (so 'homeless' also hits 'Homelessness') against the measure title +
summary + NCSL topics. One hit is enough (curated phrases are specific). No LLM.

GRAIN : one row per (ballot_measure_result_id, topic_id).
PK    : (ballot_measure_result_id, topic_id).
FK    : ballot_measure_result_id -> ballot_measure_result; topic_id -> civicsearch_topic.
matched_term: the first (alphabetical) keyword phrase that matched, as evidence.
*/

with

kw as (
    select
        t.topic_id::integer as topic_id,
        trim(k.term)        as term,
        '\m' || regexp_replace(
            regexp_replace(trim(k.term), '([.^$*+?()\[\]{}|\\])', '\\\1', 'g'),
            '\s+', '\\s+', 'g'
        )                   as term_regex
    from {{ ref('civicsearch_topic') }} t
    cross join lateral jsonb_array_elements_text(t.keyword_stats) as k(term)
    where t.source = 'curated'
      and t.topic_id::integer <> 100902   -- 'Viral' is a meeting-signal pseudo-topic, not a policy topic
      and length(trim(k.term)) >= 4

    union all

    select x.topic_id::integer, trim(x.term),
        '\m' || regexp_replace(trim(x.term), '\s+', '\\s+', 'g')
    from {{ ref('ballot_measure_topic_term') }} x
),

-- Cheap pre-filter: ONE alternation regex per topic (~140 regexes, not ~2,000 phrase
-- regexes) is tested against each measure; only the hit pairs are then re-checked per
-- phrase to find matched_term. (The naive measure x phrase cross join ran > 15 minutes.)
topic_rx as (
    select topic_id, string_agg(term_regex, '|') as rx
    from kw
    group by topic_id
),

measure as (
    select
        ballot_measure_result_id,
        concat_ws(' ', measure_title, measure_summary, array_to_string(ncsl_topics, ' ')) as haystack
    from {{ ref('ballot_measure_result') }}
),

candidate as (
    select m.ballot_measure_result_id, m.haystack, t.topic_id
    from measure m
    join topic_rx t on m.haystack ~* t.rx
)

select
    c.ballot_measure_result_id::text as ballot_measure_result_id,
    c.topic_id::integer              as topic_id,
    min(kw.term)::text               as matched_term
from candidate c
join kw on kw.topic_id = c.topic_id and c.haystack ~* kw.term_regex
group by c.ballot_measure_result_id, c.topic_id
