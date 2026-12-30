/*
public.meeting_roll_call_topic (#5632): the topics a recorded vote is about.

GRAIN: one row per vote and topic. PK (roll_call_item_id, topic_id). FKs to meeting_roll_call_item and civicsearch_topic.
A topic fits when the item's title says one of its phrases (int_topic_phrase), with the same minimum number of phrases a
transcript needs (curated_topic_link_rule), as Open Publica summaries are matched. Our own topics only.
*/
with

doc as materialized (
    -- "City Hall Annex" is a building; the search stem of annexation finds it too.
    select
        roll_call_item_id,
        to_tsvector('english', regexp_replace(item_title, '\m(hall|courthouse|building|office|school|county)\s+annex\M', ' ', 'gi')) as tsv
    from {{ ref('meeting_roll_call_item') }}
),

hit as (
    select
        d.roll_call_item_id,
        p.topic_id,
        count(distinct p.keyword)                           as n_phrases
    from doc as d
    inner join {{ ref('int_topic_phrase') }} as p
        on p.topic_source = 'curated'
       and d.tsv @@ p.q
    group by 1, 2
)

select
    h.roll_call_item_id::text                               as roll_call_item_id,
    t.topic_id::integer                                     as topic_id
from hit as h
inner join {{ ref('civicsearch_topic') }} as t
    on t.topic_id = h.topic_id
left join {{ ref('curated_topic_link_rule') }} as r
    on r.query_id = t.query_id
where h.n_phrases >= coalesce(r.min_phrase_hits, 1)
