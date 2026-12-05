{{ config(
    materialized='table',
    on_schema_change='fail',
    contract={'enforced': true},
    tags=['marts', 'news', 'api'],
    indexes=[
      {'columns': ['news_story_id'], 'unique': True},
      {'columns': ['topic_slug', 'state_code', 'story_at'], 'type': 'btree'}
    ]
) }}

/*
    news_story (#1834): the news stories a page may show. Grain: one row per news item and topic. PK
    md5(news_item_id | topic_slug). Headlines only; no article text is held.

    Two of the three gates are here, with the headline name gate also in SQL (macro news_gate); the API runs the name
    check again as a second layer. A headline that fails never reaches this table or public.news_story:
      1. Jev's headline screen says a local government body acted (is_local_government_action). The screen
         is keyed by the landed row's id, so it is joined through stg_news_item.url to news_item.url.
      2. The headline contains a keyword of its topic (curated_topics.keywords: a whole word or phrase, any
         case), so the card can quote it and mark it. match_text is the words found, as they appear in the
         headline. A story fetched for a topic whose words are not in its headline is not a row.

      3. news_gate (macros/news_gate.sql): no incident word, no given name (unless an official's or a public figure's),
         no initial, not mostly capitals, not a school topic, an http(s) link. Conservative; a bare surname can pass.

    jurisdiction_id: the place the headline names (news_item_jurisdiction.named_in_title), else null (national).
    When a headline names several, the lowest jurisdiction_id is kept so the grain holds.
*/

with screened as (
    select
        n.news_item_id,
        bool_or(sc.is_local_government_action) as is_local_government_action
    from {{ ref('news_item') }} as n
    join {{ ref('stg_news_item') }} as s on s.url = n.url
    join {{ ref('stg_jev__news_headline_screen') }} as sc on sc.news_item_id = s.news_item_id
    group by n.news_item_id
),

passed as (
    select n.*
    from {{ ref('news_item') }} as n
    join screened on screened.news_item_id = n.news_item_id
    where screened.is_local_government_action
      and nullif(trim(n.title), '') is not null
      and nullif(trim(n.url), '') is not null
),

keywords as (
    select
        t.query_id                                  as topic_slug,
        trim(k.kw)                                  as keyword,
        regexp_replace(trim(k.kw), '([.^$*+?()\[\]{}|\\])', '\\\1', 'g') as keyword_re
    from {{ ref('curated_topics') }} as t
    cross join lateral unnest(string_to_array(t.keywords, '|')) as k(kw)
    where nullif(trim(k.kw), '') is not null
),

matched as (
    select distinct on (p.news_item_id, kw.topic_slug)
        p.news_item_id,
        kw.topic_slug,
        substring(p.title from '(?i)\m' || kw.keyword_re || '\M') as match_text
    from passed as p
    join lateral unnest(p.topic_query_ids) as tq(topic_slug) on true
    join keywords as kw on kw.topic_slug = tq.topic_slug
    where p.title ~* ('\m' || kw.keyword_re || '\M')
    order by p.news_item_id, kw.topic_slug, length(kw.keyword) desc
),

place as (
    select distinct on (nj.news_item_id)
        nj.news_item_id, nj.jurisdiction_id, nj.state_code
    from {{ ref('news_item_jurisdiction') }} as nj
    where nj.named_in_title
    order by nj.news_item_id, nj.jurisdiction_id
),

candidates as (
    select
        md5(m.news_item_id || '|' || m.topic_slug)::text   as news_story_id,
        m.news_item_id::text                                as news_item_id,
        m.topic_slug::text                                  as topic_slug,
        p.title::text                                       as title,
        m.match_text::text                                  as match_text,
        p.url::text                                         as url,
        p.publisher::text                                   as publisher,
        p.story_at::timestamptz                             as story_at,
        place.state_code::text                              as state_code,
        place.jurisdiction_id::text                         as jurisdiction_id
    from matched as m
    join passed as p on p.news_item_id = m.news_item_id
    left join place on place.news_item_id = m.news_item_id
),

gated as (
    {{ news_gate('candidates') }}
)

select
    c.news_story_id, c.news_item_id, c.topic_slug, c.title, c.match_text, c.url, c.publisher, c.story_at,
    c.state_code, c.jurisdiction_id
from candidates as c
join gated as g on g.news_story_id = c.news_story_id
where not (g.f_url or g.f_term or g.f_name or g.f_initial or g.f_caps or g.f_school)
