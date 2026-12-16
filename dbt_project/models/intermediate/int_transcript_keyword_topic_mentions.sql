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
          "set local max_parallel_workers_per_gather = 4",
          "set local parallel_setup_cost = 0",
          "set local parallel_tuple_cost = 0",
          "set local min_parallel_table_scan_size = 0",
          "set local enable_indexscan = off",
          "set local enable_bitmapscan = off",
          "set local jit = off",
          "set local work_mem = '128MB'",
          "set local statement_timeout = '2h'"
        ],
        tags=['intermediate', 'transcripts', 'topic', 'keyword-fts', 'incremental']
    )
}}
{%- set max_videos = var('topic_mentions_max_videos', 5000) | int -%}
{%- set piece_chars = var('topic_mentions_piece_chars', 60000) | int -%}
{#- raise it when the way mentions are counted changes: rows counted an older way are counted again -#}
{%- set count_version = 2 -%}

/*
int_transcript_keyword_topic_mentions — how many times a curated topic's phrases are said in a meeting (#2559), the
second trend measure beside the share of recorded meetings (CLAUDE.md "Trends Are Shares", trend-measures.md).
int_transcript_keyword_topic.n_phrase_hits counts DISTINCT phrases, so a meeting that names homelessness once looks like
one that spent an hour on it; this counts every mention.

GRAIN: one row per (video_id, topic_id) for every CURATED topic link in int_transcript_keyword_topic (the same meetings
the topic maps count). n_mentions is 0 only when no phrase is found at its positions (the tsvector cap below); a
meeting with no link has no row.

HOW A MENTION IS COUNTED (from the same transcript and lexemes the link was made from: the video's chosen, longest,
transcript in event_documents, and its content_tsv):
  * each phrase is its english lexemes with their offsets (to_tsvector of the keyword, so stop words keep their gap,
    as phraseto_tsquery does); a mention is a start position of the first lexeme where every other lexeme sits at its
    offset. Case doesn't matter (lexemes are lower-cased).
  * a mention inside a longer mention of the same topic is not counted again ("data center" inside "hyperscale data
    center" is one mention), and two phrases that match the same words count once. Overlapping (not nested) mentions
    each count.
LONG TRANSCRIPTS: a tsvector keeps no position past 16,383 and at most 256 per lexeme, so content_tsv misses most of a
long meeting: on 119 transcripts over 16,383 words it gave 1,475 data center mentions of about 3,305 (2026-12-16), and long
meetings grew from 10% of transcripts in 2016 to 31% in 2026, which would bend any trend. So a transcript over
topic_mentions_piece_chars characters (default 60,000, about 12,000 words) is read in pieces of that size, each with its own
tsvector; a shorter one uses content_tsv. A phrase cut in two by a piece's edge is missed, so the count is still a floor.

INCREMENTAL: a run counts the links not counted yet, re-scanned since (_scanned_at newer than the row's
link_scanned_at) or counted an older way (count_version), for at most topic_mentions_max_videos meetings (default 5,000), so an unfinished backlog is picked up by
the next run. The cap is there for disk: some batches of 20,000 and of 10,000 meetings, with many long transcripts, passed
Postgres's 5 GB temp_file_limit (2026-12-16). So the first count takes about 63 runs: repeat the run until it adds no rows. Until then
a link with no row here is not counted yet; it never means zero mentions. A changed keyword list is counted again when
int_transcript_keyword_topic re-scans the meeting. A link it drops leaves its row here (the consumer joins to the live
links, so it is never served).

PERFORMANCE (#4055): the transcript step (piece_lex) runs on parallel workers, and the match joins one phrase table instead
of two. On the same 5,000 meetings (2026-12-16, read-only) the query took 90 s instead of 180. Postgres thinks the step
is cheap (it can't see the cost of to_tsvector), so the SET LOCALs make it choose one parallel scan of event_documents; they last only
for this model's transaction. Tried and slower: hash joins only (398 s), and matching inside the workers, which needs a
LATERAL subquery (Postgres 16 won't run one on a worker) or a jsonb lookup per word (53 s for 400 meetings, against 6 s).

PK : (video_id, topic_id) (tested unique); every row's (video_id, topic_id) is a link in int_transcript_keyword_topic.
*/

with

pending as (
    select k.video_id, k.topic_id, k._scanned_at
    from {{ ref('int_transcript_keyword_topic') }} k
    join {{ ref('civicsearch_topic') }} t
        on t.topic_id::text = k.topic_id and t.source = 'curated'
    {% if is_incremental() %}
    where not exists (
        select 1 from {{ this }} as c
        where c.video_id = k.video_id and c.topic_id = k.topic_id and c.link_scanned_at >= k._scanned_at
          and c.count_version = {{ count_version }}
    )
    {% endif %}
),

link as (
    select p.*
    from pending p
    where p.video_id in (select distinct video_id from pending order by video_id limit {{ max_videos }})
),

-- the video's chosen transcript (the longest), as int_transcript_keyword_topic picks it
doc as (
    select distinct on (d.video_id)
        d.video_id,
        d.event_document_id,
        d.content_length
    from {{ ref('event_documents') }} d
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.content_tsv is not null
      and d.video_id in (select video_id from link)
    order by d.video_id, d.content_length desc nulls last
),

-- each curated phrase as its lexemes in order, with each lexeme's offset from the first
phrase as (
    select topic_id, row_number() over () as phrase_no, array_agg(lexeme order by pos) as lexemes, array_agg(pos - p0 order by pos) as offs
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

-- the transcript's positions for each lexeme any curated phrase uses. A short transcript is one piece (its stored
-- tsvector); a long one is cut up, so no position passes the tsvector cap. #4055: one scan with no CTE in its joins (the
-- two lists are arrays, each computed once), so the costly part, cutting long transcripts into words, runs on parallel
-- workers. array[e.content] reads a long transcript from TOAST once, not once per piece.
piece_lex as materialized (
    select e.video_id, n as piece_no, x.lexeme, x.positions
    from {{ ref('event_documents') }} e
    cross join lateral unnest(array[case when e.content_length > {{ piece_chars }} then e.content end]) as c(content)
    cross join lateral generate_series(
        0, case when e.content_length > {{ piece_chars }} then (e.content_length - 1) / {{ piece_chars }} else 0 end
    ) as n
    cross join lateral unnest(
        case when e.content_length > {{ piece_chars }}
             then to_tsvector('english', substr(c.content, n * {{ piece_chars }} + 1, {{ piece_chars }}))
             else e.content_tsv end
    ) as x(lexeme, positions, weights)
    where e.event_document_id = any (array(select event_document_id from doc))
      and (select jsonb_object_agg(lexeme, 1) from topic_lexeme) ? x.lexeme
),

-- each phrase lexeme with its index and offset (one row per lexeme of each phrase)
phrase_lex as (
    select
        ph.topic_id,
        ph.phrase_no,
        ph.lexemes[i]                           as lexeme,
        ph.offs[i]                              as off,
        array_length(ph.lexemes, 1)             as n_lex,
        ph.offs[array_length(ph.offs, 1)]       as span
    from phrase ph
    cross join lateral generate_subscripts(ph.lexemes, 1) as i
),

-- every occurrence of a phrase lexeme, as the phrase start position it implies (pieces are kept 20,000 positions apart)
hit as (
    select l.video_id, l.topic_id, pl.phrase_no, (x.piece_no * 20000 + pos - pl.off)::integer as start_pos, pl.n_lex, pl.span
    from piece_lex x
    join phrase_lex pl on pl.lexeme = x.lexeme
    join link l on l.video_id = x.video_id and l.topic_id = pl.topic_id
    cross join lateral unnest(x.positions) as pos
),

-- a match: a start position where every lexeme of the phrase sits at its offset (no correlated probe: one group-by).
-- A phrase lexeme implies a start position at most once, so counting rows counts lexemes.
match as (
    select distinct video_id, topic_id, start_pos, (start_pos + max(span))::integer as end_pos
    from hit
    group by video_id, topic_id, phrase_no, start_pos
    having count(*) = max(n_lex)
),

-- a mention nested inside a longer one of the same topic is the same mention: in start order (longest first on a tie),
-- a span is nested when an earlier span already reaches its end
counted as (
    select video_id, topic_id, count(*) as n_mentions
    from (
        select m.*,
               max(end_pos) over (
                   partition by video_id, topic_id order by start_pos, end_pos desc
                   rows between unbounded preceding and 1 preceding
               ) as reach
        from match m
    ) z
    where reach is null or reach < end_pos
    group by video_id, topic_id
)

-- every link read this run gets a row, 0 when no mention is found (a re-scanned link that no longer matches is
-- overwritten, never left with its old count)
select
    l.video_id::text                    as video_id,
    l.topic_id::text                    as topic_id,
    coalesce(c.n_mentions, 0)::integer  as n_mentions,
    l._scanned_at::timestamptz          as link_scanned_at,
    {{ count_version }}::integer        as count_version,
    '{{ run_started_at }}'::timestamptz as _counted_at
from link l
left join counted c on c.video_id = l.video_id and c.topic_id = l.topic_id
