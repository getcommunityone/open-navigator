{{ config(materialized='table', tags=['meeting_comments', 'topics'],
          indexes=[{'columns': ['topic_id', 'state_code', 'meeting_date']}, {'columns': ['meeting_comment_id']}]) }}

/*
    Public comments on a curated topic, and why each one counts (#6053, part of #6033).
    Grain: one row per (topic, comment). A comment on two topics is two rows, so never add topics up.
    PK topic_comment_id. FK topic_id -> civicsearch_topic, meeting_comment_id -> meeting_comment, jurisdiction_id ->
    jurisdictions.

    A comment counts for a topic when it is a public comment (its introduction doesn't say staff, applicant or consultant)
    and either:
      own_words   its own words name the topic (meeting_comment.topic_ids, the curated_topics keywords); or
      same_block  it sits in the same comment period (block_index: comments less than 3 minutes apart) as at least two
                  public comments that do, those make up at least a third of the period, and it raises at least one of the
                  topic's own concerns (comment_concern_terms). Speakers often say "this project" without naming it (#1233).
    same_block needs a concern list for the topic, and only data centers have one. Add a list to the seed and the topic
    gets the rule.

    LEFT OUT: school board recordings (#3011) and recordings that aren't a meeting (#3009).
    PRIVACY: no comment text and no speaker name here. Join meeting_comment for what may be shown.
    data_center_comment is this table's data center rows with meeting_comment's columns, so the two always agree.
    Open Publica's comments are in topic_openpublica_comment.
    Design: web_docs/docs/development/shared-topic-tables.md
*/

with c as (
    select *
    from {{ ref('meeting_comment') }}
    where is_public_comment
      and video_id not in (select video_id from {{ ref('int_school_board_recording') }})
      and video_id not in (select video_id from {{ ref('int_not_a_meeting_recording') }})
),

own_words as (
    select distinct t.topic_id, c.meeting_comment_id, c.video_id, c.block_index
    from c
    cross join lateral unnest(c.topic_ids) as t(topic_id)
),

concerns as (
    select ct.topic_id, terms.concern_key, bool_or(terms.in_reference_list) as in_reference_list
    from {{ ref('comment_concern_terms') }} as terms
    inner join {{ ref('civicsearch_topic') }} as ct on ct.query_id = terms.topic_query_id
    group by ct.topic_id, terms.concern_key
),

block_size as (
    select video_id, block_index, count(*) as block_comments from c group by video_id, block_index
),

-- comment periods that are about the topic
topic_block as (
    select o.topic_id, o.video_id, o.block_index
    from own_words as o
    inner join block_size as b on b.video_id = o.video_id and b.block_index = o.block_index
    group by o.topic_id, o.video_id, o.block_index, b.block_comments
    having count(*) >= 2 and count(*) * 3 >= b.block_comments
),

matched as (
    select topic_id, meeting_comment_id, 'own_words' as match_basis from own_words
    union all
    select tb.topic_id, c.meeting_comment_id, 'same_block'
    from topic_block as tb
    inner join c on c.video_id = tb.video_id and c.block_index = tb.block_index
    where not coalesce(tb.topic_id = any(c.topic_ids), false)
      and exists (select 1 from concerns as k where k.topic_id = tb.topic_id and k.concern_key = any(c.concern_keys))
)

select
    md5(m.topic_id::text || '|' || m.meeting_comment_id)::text as topic_comment_id,
    m.topic_id::integer                     as topic_id,
    m.meeting_comment_id::text              as meeting_comment_id,
    c.video_id::text                        as video_id,
    c.meeting_date::date                    as meeting_date,
    c.jurisdiction_id::text                 as jurisdiction_id,
    c.state_code::text                      as state_code,
    c.state::text                           as state,
    m.match_basis::text                     as match_basis,
    k.concern_keys::text[]                  as concern_keys,
    cardinality(k.concern_keys)::integer    as concern_count,
    k.reference_concern_count::integer      as reference_concern_count,
    c.possible_minor::boolean               as possible_minor
from matched as m
inner join c on c.meeting_comment_id = m.meeting_comment_id
cross join lateral (
    select
        coalesce(array_agg(x.key order by x.key), '{}')         as concern_keys,
        count(*) filter (where cn.in_reference_list)            as reference_concern_count
    from unnest(c.concern_keys) as x(key)
    inner join concerns as cn on cn.topic_id = m.topic_id and cn.concern_key = x.key
) as k
