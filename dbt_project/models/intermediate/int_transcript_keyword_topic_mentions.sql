{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key=['video_id', 'topic_id'],
        on_schema_change='append_new_columns',
        indexes=[
          {'columns': ["topic_id"], 'type': 'btree'},
          {'columns': ["video_id"], 'type': 'btree'}
        ],
        pre_hook=[
          "set local jit = off",
          "set local work_mem = '128MB'",
          "set local statement_timeout = '2h'"
        ],
        tags=['intermediate', 'transcripts', 'topic', 'keyword-fts', 'incremental']
    )
}}
{%- set full_scan = (not is_incremental()) or var('full_run', false) -%}

/*
int_transcript_keyword_topic_mentions — how many times a curated topic's phrases are said in a meeting (#2559), the
second trend measure beside the share of recorded meetings (CLAUDE.md "Trends Are Shares", trend-measures.md).
int_transcript_keyword_topic.n_phrase_hits counts DISTINCT phrases, so a meeting that names homelessness once looks like
one that spent an hour on it; this counts every mention.

GRAIN: one row per (video_id, topic_id) for every CURATED topic link in int_transcript_keyword_topic (the same meetings
the topic maps count). n_mentions >= 1 on every row; a meeting with no link has no row (0 mentions).

HOW A MENTION IS COUNTED (from the same transcript and lexemes the link was made from: the video's chosen, longest,
transcript in event_documents, and its content_tsv):
  * each phrase is its english lexemes with their offsets (to_tsvector of the keyword, so stop words keep their gap,
    as phraseto_tsquery does); a mention is a start position of the first lexeme where every other lexeme sits at its
    offset. Case doesn't matter (lexemes are lower-cased).
  * a mention inside a longer mention of the same topic is not counted again ("data center" inside "hyperscale data
    center" is one mention), and two phrases that match the same words count once. Overlapping (not nested) mentions
    each count.
LIMIT (stated, not hidden): Postgres keeps at most 256 positions per lexeme and none past 16,383 in a tsvector, so in a
very long transcript a very frequent phrase is under-counted. The count is a floor, never inflated.

INCREMENTAL: a run reads only links whose _scanned_at is newer than the newest one already counted (a re-scanned link
is re-counted); --vars '{full_run: true}' counts every link. A link that int_transcript_keyword_topic drops leaves its
row here until a full run (the consumer joins to the live links, so it is never served).

PK : (video_id, topic_id) (tested unique); every row's (video_id, topic_id) is a link in int_transcript_keyword_topic.
*/

with

link as (
    select k.video_id, k.topic_id, k._scanned_at
    from {{ ref('int_transcript_keyword_topic') }} k
    join {{ ref('civicsearch_topic') }} t
        on t.topic_id::text = k.topic_id and t.source = 'curated'
    {% if not full_scan %}
    where k._scanned_at > (select coalesce(max(link_scanned_at), '1900-01-01'::timestamptz) from {{ this }})
    {% endif %}
),

-- the video's chosen transcript (the longest), as int_transcript_keyword_topic picks it
doc as (
    select distinct on (d.video_id)
        d.video_id,
        d.event_document_id
    from {{ ref('event_documents') }} d
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.content_tsv is not null
      and d.video_id in (select video_id from link)
    order by d.video_id, d.content_length desc nulls last
),

-- each curated phrase as its lexemes in order, with each lexeme's offset from the first
phrase as (
    select topic_id, keyword, array_agg(lexeme order by pos) as lexemes, array_agg(pos - p0 order by pos) as offs
    from (
        select distinct
            p.topic_id::text                                                   as topic_id,
            p.keyword,
            u.lexeme,
            pos,
            min(pos) over (partition by p.topic_id, p.keyword)                 as p0
        from {{ ref('int_topic_phrase') }} p
        cross join lateral unnest(to_tsvector('english', p.keyword)) as u(lexeme, positions, weights)
        cross join lateral unnest(u.positions) as pos
        where p.topic_source = 'curated'
    ) z
    group by topic_id, keyword
),

topic_lexeme as (
    select distinct topic_id, unnest(lexemes) as lexeme from phrase
),

-- the transcript's positions for each lexeme any of the topic's phrases uses (one TOAST read per transcript)
pair_lex as (
    select l.video_id, l.topic_id, x.lexeme, x.positions
    from link l
    join doc d on d.video_id = l.video_id
    join (
        select e.event_document_id, unnest(array[e.content_tsv]) as tsv
        from {{ ref('event_documents') }} e
        where e.event_document_id in (select event_document_id from doc)
    ) e on e.event_document_id = d.event_document_id
    cross join lateral unnest(e.tsv) as x(lexeme, positions, weights)
    join topic_lexeme tl on tl.topic_id = l.topic_id and tl.lexeme = x.lexeme
),

-- one row per phrase match: where it starts and ends in the transcript
match as (
    select distinct
        f.video_id,
        f.topic_id,
        s.p::integer                                           as start_pos,
        (s.p + ph.offs[array_length(ph.offs, 1)])::integer     as end_pos
    from pair_lex f
    join phrase ph on ph.topic_id = f.topic_id and ph.lexemes[1] = f.lexeme
    cross join lateral unnest(f.positions) as s(p)
    where not exists (
        select 1
        from generate_subscripts(ph.lexemes, 1) as i
        where i > 1
          and not exists (
              select 1 from pair_lex o
              where o.video_id = f.video_id and o.topic_id = f.topic_id and o.lexeme = ph.lexemes[i]
                and (s.p + ph.offs[i]) = any (o.positions)
          )
    )
),

-- a mention nested inside a longer one of the same topic is the same mention
counted as (
    select m.video_id, m.topic_id, count(*) as n_mentions
    from match m
    where not exists (
        select 1 from match o
        where o.video_id = m.video_id and o.topic_id = m.topic_id
          and o.start_pos <= m.start_pos and o.end_pos >= m.end_pos
          and (o.start_pos, o.end_pos) <> (m.start_pos, m.end_pos)
    )
    group by m.video_id, m.topic_id
)

select
    c.video_id::text                    as video_id,
    c.topic_id::text                    as topic_id,
    c.n_mentions::integer               as n_mentions,
    l._scanned_at::timestamptz          as link_scanned_at,
    '{{ run_started_at }}'::timestamptz as _counted_at
from counted c
join link l on l.video_id = c.video_id and l.topic_id = c.topic_id
