{{ config(severity='error', tags=['topic', 'transcript', 'keyword-fts', 'freshness']) }}

/*
#3050: topic_transcript_link must hold every curated-topic link int_transcript_keyword_topic found.

topic_transcript_link reads its links from int_transcript_keyword_topic and only adds a quote, so the two
should match row for row on the curated topics. On 2026-12-10 they didn't: the tagger re-scanned every topic
on 2026-12-08 (the topic consolidation), the link table was last built on 2026-12-07, and 897,514 curated links
(3,679 of them for data centers) never reached the map, the topic meeting lists or the meeting pickers.

Returns one row per curated topic with tagged meetings missing from topic_transcript_link. Run it after both
models; a row means topic_transcript_link needs a run (or one of its joins drops rows, which is a bug).
*/

select
    k.topic_id,
    count(*) as missing_links,
    min(k.video_id) as example_video_id
from {{ ref('int_transcript_keyword_topic') }} k
join {{ ref('civicsearch_topic') }} t
    on t.topic_id::text = k.topic_id
   and t.source = 'curated'
where not exists (
    select 1
    from {{ ref('topic_transcript_link') }} l
    where l.topic_id = k.topic_id::integer
      and l.video_id = k.video_id
)
group by k.topic_id
