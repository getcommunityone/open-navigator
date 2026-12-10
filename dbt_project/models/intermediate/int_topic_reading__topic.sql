{{ config(materialized='table', tags=['intermediate', 'unit_readings']) }}

/*
    int_topic_reading__topic (#3025): the words that mark a passage as being about a topic, for the topics the unit
    readings cover (seed unit_reading_scope). Grain: one row per topic_slug.

    keyword_regex is built from the topic's curated keywords (curated_topics.keywords): any one of them as whole
    words, with a space or hyphen between words ("short term rental", "short-term rental") and an optional plural
    ending. It is the one definition of "says the topic": int_topic_reading__passage uses it as is, and the unit
    builder (ingestion.meetings.reading_units) reads it from here and swaps \y for \b.
*/

with scope_topic as (
    select distinct topic_slug from {{ ref('unit_reading_scope') }}
),

keyword as (
    select distinct
        t.query_id::text          as topic_slug,
        t.topic_id::integer       as topic_id,
        t.name::text              as topic_name,
        lower(btrim(k.kw))        as kw
    from {{ ref('curated_topics') }} as t
    inner join scope_topic as s on s.topic_slug = t.query_id
    cross join lateral regexp_split_to_table(t.keywords, '\|') as k(kw)
    where btrim(k.kw) <> ''
)

select
    topic_slug::text                as topic_slug,
    topic_id::integer               as topic_id,
    topic_name::text                as topic_name,
    ('\y(?:' || string_agg(
        regexp_replace(regexp_replace(kw, '([.^$*+?()\[\]{}|\\])', '\\\1', 'g'), '[\s-]+', '[\\s-]+', 'g'),
        '|' order by length(kw) desc, kw
    ) || ')(?:s|es)?\y')::text      as keyword_regex,
    count(*)::integer               as keywords
from keyword
group by 1, 2, 3
