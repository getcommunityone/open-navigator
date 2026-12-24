{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key='topic_transcript_link_id',
        pre_hook=["set local statement_timeout = '{{ var('statement_timeout', '3h') }}'"],
        post_hook=["{{ topic_link_sync() }}", "{{ topic_quote_stamp_sync() }}", "{{ topic_quote_screen_sync() }}"],
        indexes=[
          {'columns': ["topic_id, state_code"], 'type': 'btree'},
          {'columns': ["video_id"], 'type': 'btree'},
          {'columns': ["topic_id", "event_date"], 'type': 'btree'}
        ],
        on_schema_change='fail',
        tags=['marts', 'civic', 'meeting-browse', 'topic', 'transcript', 'keyword-fts', 'incremental'],
        contract={'enforced': true}
    )
}}

{#- #3462: merge updates rows in place; delete+insert deleted rows meeting_passage_speaker still references (FK). -#}
{#- #2510: quotes are cut only for links new to this table or re-scanned by the latest int_transcript_keyword_topic run.
    --vars '{full_run: true}' cuts them all again, without a table swap. -#}
{%- set full_scan = (not is_incremental()) or var('full_run', false) -%}

/*
public.topic_transcript_link — curated TOPIC <-> meeting transcript links, each
carrying a VERBATIM, highlighted evidence passage. Powers the "Meetings that
discuss <topic>" tiles on Browse Topics (issue #500, e.g. "Data centers").

WHY A STORED PASSAGE: the CLAUDE.md match-evidence rule wants every filtered tile
to quote where the term appears. Production (Neon) event_documents carries NO
transcript `content` (#496), so the API can't run ts_headline live there. The
passage is cut here, in dbt, from the full local transcript, and published as a
small column (one ~500-char passage per row).

SCOPE: curated topics only (civicsearch_topic.source = 'curated'). The
CivicSearch topics' keyword links number ~80k and would cost tens of MB on Neon;
they keep their existing decision cards.

LINKS = int_transcript_keyword_topic's curated rows, unchanged (1 specific
keyword-phrase hit; the place must resolve to a state). So this mart's counts
equal browse_transcript_count / browse_entity_state_transcript_count for the topic.

PASSAGE: ts_headline('english', content, <OR of the topic's phrase tsqueries>)
with <mark>…</mark> around the matched words (the highlightSnippet convention).
It is a verbatim excerpt of the caption text: never paraphrased. NO LLM.
On very long transcripts ts_headline over the whole text can return no highlight;
the passage is then re-cut from a 3,000-char window around the first mention. If
neither carries a <mark>, evidence_passage is NULL (never an unhighlighted quote
posing as evidence) and the tile shows no quote.

GRAIN: one row per (topic_id, video_id).
PK   : topic_transcript_link_id = md5(topic_id|video_id).
FK   : topic_id -> civicsearch_topic (enforced).

SOURCE : int_transcript_keyword_topic, civicsearch_topic, event_documents, stg_openpublica__transcript (start times).
TARGET : public.topic_transcript_link (served via publish_public_serving).

INCREMENTAL (#2510): an incremental run cuts quotes only for links new to this table or re-scanned by the latest
int_transcript_keyword_topic run (its _scanned_at); topic_link_sync() removes links that left and refreshes place and
hit counts. Run this model after int_transcript_keyword_topic in the same nightly build; if a run is skipped, use
--vars '{full_run: true}' to cut every quote again.

TIME (#1495): about 28 ms a link, so a catch-up of 77,000 links takes roughly 40 minutes; the limit is 3 hours because a
missed night doubles the next one. full_run cuts all 1.76 million again, about 14 hours: add statement_timeout: 20h to --vars.

PERF (#2050): an index on video_id. The served meeting_comment view filters on video_id IN (SELECT video_id FROM
topic_transcript_link); without it the topic meetings list rescanned all ~556k rows per comment (30-60 s a page).
*/

{%- set hl_opts = "'MaxFragments=2, MinWords=12, MaxWords=35, FragmentDelimiter=\" … \", StartSel=<mark>, StopSel=</mark>'" -%}

with

curated_topic as (
    select topic_id, keyword_stats
    from {{ ref('civicsearch_topic') }}
    where source = 'curated'
),

-- One OR-tsquery per curated topic, built from the same phrases the link model
-- matched (phraseto_tsquery sanitizes each keyword; no raw text becomes an
-- operator). Used only to place the <mark> highlights.
-- kw_regex: the same keywords as a case-insensitive word-start regex (regex
-- metacharacters escaped, spaces -> \s+), used only to find WHERE in a very long
-- transcript the first mention sits (see PASSAGE below).
topic_query as (
    select
        t.topic_id,
        -- Parenthesize each already-stemmed phrase and cast ::tsquery below
        -- (never to_tsquery('english', ...), which runs the stemmer a second
        -- time and turns 'licens' -> 'licen', 'picklebal' -> 'pickleb', etc., #1915).
        string_agg(distinct '(' || nullif(phraseto_tsquery('english', kw.elem)::text, '') || ')', ' | ') as tsq,
        string_agg(
            distinct '\m' || regexp_replace(
                regexp_replace(trim(kw.elem), '([.^$*+?()\[\]{}|\\])', '\\\1', 'g'),
                '\s+', '\\s+', 'g'
            ),
            '|'
        ) as kw_regex
    from curated_topic t
    cross join lateral jsonb_array_elements_text(t.keyword_stats) as kw(elem)
    group by t.topic_id
),

link as (
    select
        l.topic_id::integer     as topic_id,
        l.video_id,
        l.state_code,
        l.jurisdiction_name,
        l.n_phrase_hits
    from {{ ref('int_transcript_keyword_topic') }} l
    join curated_topic t
        on t.topic_id = l.topic_id::integer
    {% if not full_scan %}
    where not exists (
            select 1 from {{ this }} x
            where x.topic_id = l.topic_id::integer and x.video_id = l.video_id
          )
       or l._scanned_at >= (select max(_scanned_at) from {{ ref('int_transcript_keyword_topic') }})
    {% endif %}
),

-- Same canonical transcript the link model matched: longest per video_id.
doc as (
    select distinct on (d.video_id)
        d.video_id,
        d.content,
        d.event_title,
        d.event_date,
        d.state_code,
        d.state,
        d.city,
        d.jurisdiction_name,
        d.video_url,
        -- #2733: older Open Publica rows hold no segments here, so they are read from its own transcript.
        case when d.segments is null and d.video_id like 'openpublica:%' then (
            select t.segments
            from {{ ref('stg_openpublica__transcript') }} t
            where t.meeting_id = split_part(d.video_id, ':', 2)
        ) else d.segments end as segments
    from {{ ref('event_documents') }} d
    where d.document_type = 'transcript'
      and d.video_id in (select video_id from link)
      and d.content_tsv is not null
    order by d.video_id, d.content_length desc nulls last
)

-- First locate the first keyword mention (cheap regex scan) and run ts_headline on a 3,000-char
-- window around it; only fall back to ts_headline over the full transcript when that window
-- returns no <mark> highlight (#1495).
, passage as (
select
    md5(l.topic_id::text || '|' || l.video_id)::text as topic_transcript_link_id,
    l.topic_id::integer                              as topic_id,
    l.video_id::text                                 as video_id,
    d.event_title::text                              as event_title,
    d.event_date::date                               as event_date,
    -- Place comes from the link model (the same place its state counts use);
    -- state/city are only carried when the document agrees on the state, or a reviewed correction names it (#5237).
    l.state_code::text                               as state_code,
    case when d.state_code = l.state_code then d.state when pc.state_code = l.state_code then pc.state end::text as state,
    case when l.state_code in (d.state_code, pc.state_code) then d.city end::text as city,
    l.jurisdiction_name::text                        as jurisdiction_name,
    d.video_url::text                                as video_url,
    l.n_phrase_hits::integer                         as n_keyword_hits,
    st.start_seconds::numeric                        as start_seconds,
    case
        when h.window_hl like '%<mark>%' then h.window_hl
        else (
            select nullif(trim(f.hl), '')
            from (
                select ts_headline('english', d.content, q.tsq::tsquery, {{ hl_opts }}) as hl
            ) f
            where f.hl like '%<mark>%'
        )
    end::text                                        as evidence_passage,
    -- The words around the first mention (#1135): the highlight can cut "I'm" off the front of a quote, so the
    -- sensitive-topic screen reads this too. Never served.
    case when p.pos > 0 then substr(d.content, greatest(1, p.pos - 400), 800) end as screen_context
from link l
join doc d
    on d.video_id = l.video_id
left join {{ ref('int_transcript_place_correction') }} pc
    on pc.video_id = l.video_id
join topic_query q
    on q.topic_id = l.topic_id
cross join lateral (
    select regexp_instr(d.content, q.kw_regex, 1, 1, 0, 'i') as pos
) p
cross join lateral (
    select case
        when p.pos > 0 then nullif(trim(ts_headline(
            'english',
            substr(d.content, greatest(1, p.pos - 1500), 3000),
            q.tsq::tsquery,
            {{ hl_opts }}
        )), '')
    end as window_hl
) h
-- #2547: where in the recording the topic first comes up, from the timed captions (YouTube, Granicus and Open Publica
-- transcripts carry them; LocalView text does not). A phrase split across two captions is found by joining each
-- caption with the next, used only when no single caption holds a keyword. Null without timings: the card then plays from the start, never a guess.
cross join lateral (
    -- The first caption that holds a keyword by itself; only when none does, the first pair it spans.
    -- #1495: captions are read in time order and the search stops at the first match, and pairs are built only when no
    -- caption matched. Testing every caption twice was 94% of this model's time and ran past its time limit.
    -- "offset 0" keeps the sort below the keyword test, so LIMIT 1 can stop early.
    select coalesce(
        (
            select o.cue_start
            from (
                select
                    (e.value->>'start')::numeric as cue_start,
                    e.value->>'text' as own_text
                from jsonb_array_elements(
                    case when jsonb_typeof(d.segments) = 'array' then d.segments else '[]'::jsonb end
                ) as e(value)
                order by 1
                offset 0
            ) o
            where o.own_text ~* q.kw_regex
            limit 1
        ),
        (
            select r.cue_start
            from (
                select
                    (e.value->>'start')::numeric as cue_start,
                    coalesce(e.value->>'text', '') || ' ' || coalesce(lead(e.value->>'text') over (order by e.ordinality), '') as pair_text
                from jsonb_array_elements(
                    case when jsonb_typeof(d.segments) = 'array' then d.segments else '[]'::jsonb end
                ) with ordinality as e(value, ordinality)
                order by 1
                offset 0
            ) r
            where r.pair_text ~* q.kw_regex
            limit 1
        )
    ) as start_seconds
) st
)

-- Sensitive topics (#1135): a passage where a speaker talks about their own status (housing, immigration, health or
-- addiction, being a victim) is not served; the tile then shows no quote. Rule and limits: macros/sensitive_topic_evidence.sql.
select
    p.topic_transcript_link_id,
    p.topic_id,
    p.video_id,
    p.event_title,
    p.event_date,
    p.state_code,
    p.state,
    p.city,
    p.jurisdiction_name,
    p.video_url,
    p.n_keyword_hits,
    ({{ screen_first_person_status('p.evidence_passage', 'p.topic_id', 'p.screen_context') }})::text as evidence_passage,
    p.start_seconds
from passage p
