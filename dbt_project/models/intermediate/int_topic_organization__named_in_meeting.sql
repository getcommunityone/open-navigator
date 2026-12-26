{#- #1364: Postgres can't tell how many words a passage holds or how few candidates share one, so it chose to sort all
    ~90 million passage words on disk (past temp_file_limit, 5 GB). Without merge joins it keeps the small candidate list
    in memory and streams the words past it. The settings last only for this model's transaction. -#}
{{ config(
    materialized='table',
    pre_hook=[
      "set local jit = off",
      "set local work_mem = '128MB'",
      "set local enable_mergejoin = off"
    ],
    tags=['intermediate', 'topic', 'organization']
) }}

/*
    Nonprofits named in a recorded meeting on a curated topic, near the topic's words, in their own state (#1345).
    One row per (topic_id, master_org_id): the most recent such mention.

    High precision by construction:
      1. Passages: the transcript's own words (~125 characters either side) around every hit of the topic's keyword
         phrases (topic_passage, #1364), plus the meeting's stored evidence passage (topic_transcript_link.evidence_passage). A name said elsewhere in a three-hour meeting does not count.
      2. Candidates (int_topic_organization__name_candidate): nonprofits in the meeting's state whose name is long
         enough, held by no other nonprofit in that state, and has a word that is rare in topic passages. A candidate
         must be based in the meeting's city, or already tied to the topic by a rule
         (int_topic_organization__rule_match), e.g. a statewide advocacy group.
      3. Match: the passage contains the whole name, word for word (a full-text phrase match, then a regex on the
         passage's own words).

      4. Privacy: addresses and private names are masked, and on the sensitive topics a passage in the first person is
         left out.

    match_text is the passage with the name and the topic's words in <mark>; match_video_id / match_source_url /
    match_date / match_place name the meeting.
*/

with

curated_topic as (
    select topic_id, keyword_stats
    from {{ ref('civicsearch_topic') }}
    where source = 'curated'
),

topic_rx as (
    select t.topic_id, '(' || string_agg(distinct lower(k.elem), '|') || ')' as rx
    from curated_topic as t
    cross join lateral jsonb_array_elements_text(t.keyword_stats) as k(elem)
    where k.elem ~ '^[A-Za-z0-9 -]+$'
    group by t.topic_id
),

topic_doc as (
    select distinct on (k.topic_id, k.video_id)
        k.topic_id,
        k.video_id,
        k.state_code,
        lower(nullif(trim(k.city), ''))                                  as city,
        k.event_date,
        coalesce(k.video_url, 'https://www.youtube.com/watch?v=' || k.video_id) as video_url,
        coalesce(nullif(trim(k.jurisdiction_name), ''), nullif(trim(k.city), '')) as place_name
    from {{ ref('topic_transcript_link') }} as k
    where k.state_code is not null
    order by k.topic_id, k.video_id, k.event_date desc nulls last
),

rule_linked as (
    select distinct topic_id, master_org_id from {{ ref('int_topic_organization__rule_match') }}
),

-- What to look for: a candidate's rarest word in its own city, or on a topic a rule ties it to. One text key each, so
-- Postgres hashes on the word and the place together; given separate columns it compared every organization of a city
-- with every passage there.
word_key as (
    select master_org_id, 'c|' || rare_lexeme || '|' || state_code || '|' || city_norm as k
    from {{ ref('int_topic_organization__name_candidate') }}
    where city_norm is not null

    union all

    select ca.master_org_id, 't|' || ca.rare_lexeme || '|' || ca.state_code || '|' || r.topic_id::text as k
    from {{ ref('int_topic_organization__name_candidate') }} as ca
    inner join rule_linked as r on r.master_org_id = ca.master_org_id
),

-- Passages (#1364): every ~250-character window around each phrase hit in the last 12 months (topic_passage, passage_no
-- 1..100), plus the topic's stored evidence passage of any year (passage_no 0) without its <mark> tags. The evidence
-- passage is kept because ts_headline picks its own fragments and can reach words outside the fixed windows, and because
-- it covers the older meetings.
passage as not materialized (
    select p.topic_id, p.video_id, p.state_code, lower(nullif(trim(k.city), '')) as city, p.passage_no, p.passage_tsv
    from {{ ref('topic_passage') }} as p
    inner join {{ ref('topic_transcript_link') }} as k on k.topic_id = p.topic_id and k.video_id = p.video_id

    union all

    select
        k.topic_id, k.video_id, k.state_code, lower(nullif(trim(k.city), '')) as city, 0 as passage_no,
        to_tsvector('english', regexp_replace(k.evidence_passage, '</?mark>', '', 'g')) as passage_tsv
    from {{ ref('topic_transcript_link') }} as k
    where k.state_code is not null and k.evidence_passage is not null
),

-- Passages that hold a candidate's rarest word, there or on that topic.
word_hit as materialized (
    select distinct w.master_org_id, p.topic_id, p.video_id, p.passage_no
    from passage as p
    cross join lateral unnest(p.passage_tsv) as x
    cross join lateral (values
        ('c|' || x.lexeme || '|' || p.state_code || '|' || p.city),
        ('t|' || x.lexeme || '|' || p.state_code || '|' || p.topic_id::text)
    ) as v(k)
    inner join word_key as w on w.k = v.k
),

-- The words of each hit, read once per hit. offset 0 keeps this a step of its own, so the text is fetched by key.
hit_text as (
    select h.master_org_id, h.topic_id, h.video_id, h.passage_no, t.raw_text
    from word_hit as h
    cross join lateral (
        select p.passage_text as raw_text
        from {{ ref('topic_passage') }} as p
        where h.passage_no > 0 and p.topic_id = h.topic_id and p.video_id = h.video_id and p.passage_no = h.passage_no
        union all
        select regexp_replace(k.evidence_passage, '</?mark>', '', 'g') as raw_text
        from {{ ref('topic_transcript_link') }} as k
        where h.passage_no = 0 and k.topic_id = h.topic_id and k.video_id = h.video_id
        offset 0
    ) as t
),

-- Of those, the passages that hold the whole name as a phrase.
pairs as materialized (
    select h.master_org_id, c.org_name, c.clean, h.topic_id, h.video_id, h.passage_no, h.raw_text
    from hit_text as h
    inner join {{ ref('int_topic_organization__name_candidate') }} as c on c.master_org_id = h.master_org_id
    where to_tsvector('english', h.raw_text) @@ phraseto_tsquery('english', c.clean)
),

matched as (
    select
        pr.topic_id, pr.master_org_id, pr.org_name, pr.passage_no, d.video_id, d.event_date, d.video_url, d.place_name, r.rx,
        q.passage_text,
        '\m' || regexp_replace(pr.clean, ' +', '\W+', 'g') || '\M'      as name_rx
    from pairs as pr
    inner join topic_doc as d on d.topic_id = pr.topic_id and d.video_id = pr.video_id
    inner join topic_rx as r on r.topic_id = pr.topic_id
    -- Privacy (AGENTS.md): home addresses and private names are masked in the stored words, before the name is checked
    -- and marked. The API masks them again when it serves match_text.
    cross join lateral (
        select {{ redact_person_names('pr.raw_text') }} as passage_text
        offset 0
    ) as q
    -- On the sensitive topics (macros/sensitive_topic_evidence.sql) a window with "I", "my" or "me" in it may be a
    -- resident's own story next to a shelter's or clinic's name. The window is short, so the status itself can sit just
    -- outside it: any first person rules it out, and another meeting or an official's words can still name the group.
    where not (
        pr.topic_id in ({{ sensitive_topic_ids() }})
        and q.passage_text ~* '\m(i|me|my|mine|myself)\M'
    )
),

verified as (
    select * from matched where passage_text ~* name_rx
)

select distinct on (v.topic_id, v.master_org_id)
    v.topic_id::integer                                                    as topic_id,
    v.master_org_id::text                                                  as master_org_id,
    -- The name in <mark>, and the topic's words too unless that would nest marks (then the name alone).
    (case when both_marked ~ '<mark>[^<]*<mark>' or both_marked ~ '</mark>[^<]*</mark>' then name_marked else both_marked end)::text
                                                                           as match_text,
    v.video_id::text                                                       as match_video_id,
    v.video_url::text                                                      as match_source_url,
    v.event_date::date                                                     as match_date,
    v.place_name::text                                                     as match_place
from (
    select
        vv.*,
        regexp_replace(trim(vv.passage_text), '(' || vv.name_rx || ')', '<mark>\1</mark>', 'gi')        as name_marked,
        regexp_replace(
            regexp_replace(trim(vv.passage_text), '(' || vv.name_rx || ')', '<mark>\1</mark>', 'gi'),
            '(\m' || vv.rx || '\M)(?![^<]*</mark>)', '<mark>\1</mark>', 'gi')                       as both_marked
    from verified as vv
) as v
order by v.topic_id, v.master_org_id, v.event_date desc nulls last, v.video_id, v.passage_no
