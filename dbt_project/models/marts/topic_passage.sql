{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key='topic_passage_id',
        indexes=[
          {'columns': ["topic_id", "video_id"], 'type': 'btree'},
          {'columns': ["state_code"], 'type': 'btree'}
        ],
        post_hook=["{{ topic_passage_sync() }}"],
        on_schema_change='fail',
        tags=['marts', 'topic', 'transcript', 'incremental'],
        contract={'enforced': true}
    )
}}

/*
    gold.topic_passage: the transcript's own words around EVERY hit of a curated topic's phrases (#1364).
    One row per (topic_id, video_id, passage_no). PK topic_passage_id = md5(topic_id|video_id|passage_no).
    FK topic_id -> civicsearch_topic.

    WHY: topic_transcript_link keeps one ~311-char evidence passage per topic meeting. int_topic_organization__named_in_meeting
    looked for nonprofit names only there. Splitting every full transcript (~20k, ~1 GB of text) at the topic's phrases inside
    that model took more than 20 minutes. Here the split runs once per transcript, and only for transcripts new to this table.

    WINDOW: ~125 characters either side of each phrase hit (hit text included), cut in SQL from event_documents.content:
    regexp_split_to_array(content, rx) gives the text between hits, regexp_matches(content, rx) the hits, in the same order,
    so hit i is right(piece[i], 125) || hit[i] || left(piece[i+1], 125). One linear pass per transcript. The regex is the
    word-start, case-insensitive phrase regex topic_transcript_link uses (topic keyword_stats, regex metacharacters escaped).
    passage_text is verbatim caption text (no <mark>); passage_tsv = to_tsvector('english', passage_text).

    CAP: the first 100 hits of a (topic, video) are kept (passage_no 1..100), in transcript order. Windows of close hits
    overlap and are kept, so no hit loses its context. A topic meeting with more than 100 hits is rare and loses only
    the names said beyond its 100th hit.

    PERIOD: meetings of the last 12 months (var topic_passage_months). The nonprofit match keeps each organization's most
    recent mention, and every topic meeting since the start would be about 8.4 million rows and 8 GB, against about 2
    million rows and 2 GB. topic_passage_sync() keeps only passages whose topic link is still in the period.

    INCREMENTAL: the links are topic_transcript_link's (topic_id, video_id) rows. An incremental run cuts only links with
    no passage row yet (anti-join on this table: a link whose transcript has no hit leaves no row and is cut again, cheap
    because it is one regex miss). topic_passage_sync() deletes passages of links that left topic_transcript_link. Run it
    after topic_transcript_link in the nightly build. A re-fetched transcript or a changed topic keyword list needs
    --full-refresh (merge cannot remove passage numbers past the new count).

    SOURCE: topic_transcript_link, civicsearch_topic, event_documents.   TARGET: gold.topic_passage (not published to public).
*/

{%- set max_passages = 100 -%}
{%- set window_months = var('topic_passage_months', 12) | int -%}
{%- set half_window = 125 -%}

with

curated_topic as (
    select topic_id, keyword_stats
    from {{ ref('civicsearch_topic') }}
    where source = 'curated'
),

topic_rx as (
    select
        t.topic_id,
        '(' || string_agg(
            distinct '\m' || regexp_replace(
                regexp_replace(trim(kw.elem), '([.^$*+?()\[\]{}|\\])', '\\\1', 'g'),
                '\s+', '\\s+', 'g'),
            '|') || ')' as rx
    from curated_topic as t
    cross join lateral jsonb_array_elements_text(t.keyword_stats) as kw(elem)
    where nullif(trim(kw.elem), '') is not null
    group by t.topic_id
),

link as (
    select l.topic_id::integer as topic_id, l.video_id, l.state_code, l.state
    from {{ ref('topic_transcript_link') }} as l
    where l.event_date >= current_date - interval '{{ window_months }} months'
    {% if is_incremental() %}
      and not exists (
        select 1 from {{ this }} as x where x.topic_id = l.topic_id and x.video_id = l.video_id
    )
    {% endif %}
),

-- Same canonical transcript the link model cut from: the longest per video_id.
doc as (
    select distinct on (d.video_id)
        d.video_id, d.content, d.event_date, d.state_code, d.city
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and d.video_id in (select video_id from link)
      and d.content is not null
    order by d.video_id, d.content_length desc nulls last
),

cut as (
    select
        l.topic_id,
        l.video_id,
        l.state_code,
        l.state,
        case when d.state_code = l.state_code then d.city end as city,
        d.event_date,
        h.pieces,
        h.hits
    from link as l
    inner join doc as d on d.video_id = l.video_id
    inner join topic_rx as r on r.topic_id = l.topic_id
    cross join lateral (
        select
            regexp_split_to_array(d.content, r.rx, 'i') as pieces,
            array(select m[1] from regexp_matches(d.content, r.rx, 'gi') as m) as hits
        offset 0  -- keeps this a step of its own: folded into `windowed`, both regexes ran again for every passage
    ) as h
),

windowed as (
    select
        c.topic_id, c.video_id, c.state_code, c.state, c.city, c.event_date,
        g.i                                                      as passage_no,
        trim(regexp_replace(
            right(c.pieces[g.i], {{ half_window }}) || c.hits[g.i] || left(c.pieces[g.i + 1], {{ half_window }}),
            '\s+', ' ', 'g'))                                    as passage_text
    from cut as c
    cross join lateral generate_series(1, least(coalesce(cardinality(c.hits), 0), {{ max_passages }})) as g(i)
)

select
    md5(w.topic_id::text || '|' || w.video_id || '|' || w.passage_no::text)::text as topic_passage_id,
    w.topic_id::integer                       as topic_id,
    w.video_id::text                          as video_id,
    w.passage_no::integer                     as passage_no,
    w.state_code::text                        as state_code,
    w.state::text                             as state,
    w.city::text                              as city,
    w.event_date::date                        as event_date,
    w.passage_text::text                      as passage_text,
    to_tsvector('english', w.passage_text)    as passage_tsv
from windowed as w
where w.passage_text <> ''
