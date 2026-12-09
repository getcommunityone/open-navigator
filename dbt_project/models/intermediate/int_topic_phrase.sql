{{ config(materialized='table', tags=['intermediate', 'topic', 'keyword-fts']) }}

/*
int_topic_phrase (#2683): the phrases int_transcript_keyword_topic matches against transcripts.

One row per (topic, keyword phrase), with the phrase as a sanitized phrase tsquery (`q`). CivicSearch topics keep
multi-word phrases only; curated topics (#500) keep every keyword. Procedural boilerplate phrases are dropped.
It is a table, not a CTE, so the transcript match can read it from parallel workers (CTE scans are
parallel-restricted). About a thousand rows, rebuilt every run.
*/
select
    t.topic_id,
    t.name                                              as topic_name,
    t.source                                            as topic_source,
    kw.elem                                             as keyword,
    phraseto_tsquery('english', kw.elem)                as q
from {{ ref('civicsearch_topic') }} t
cross join lateral jsonb_array_elements_text(t.keyword_stats) as kw(elem)
-- CivicSearch: multi-word phrases only. Curated (issue #500): every keyword, single words included.
where (
        t.source = 'curated'
     or array_length(regexp_split_to_array(trim(kw.elem), '\s+'), 1) >= 2
  )
  and phraseto_tsquery('english', kw.elem)::text <> ''
  -- Procedural boilerplate present in 20k-66k meetings, with no topical meaning.
  and phraseto_tsquery('english', kw.elem)::text <> all (array[
      phraseto_tsquery('english', 'moving forward')::text,
      phraseto_tsquery('english', 'move forward')::text,
      phraseto_tsquery('english', 'floor is yours')::text,
      phraseto_tsquery('english', 'motion to adjourn')::text,
      phraseto_tsquery('english', 'entertain a motion to adjourn')::text,
      phraseto_tsquery('english', 'will faithfully')::text
  ])
