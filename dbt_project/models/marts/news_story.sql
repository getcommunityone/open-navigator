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
      4. The publisher is not a hate site or the outlet of one side of a question (seed news_excluded_source, #5603).

    jurisdiction_id: the place the headline names (news_item_jurisdiction.named_in_title), else null (national).
    When a headline names several, the lowest jurisdiction_id is kept so the grain holds.

    Pasted stories (#3199): a person pastes Google News results on /admin/news-refresh and keeps the stories that are
    about the topic (stg_news_paste_story). They skip gates 1 and 2 (a person chose them for the topic; match_text is
    the topic word when the headline has one, else null) but pass news_gate like every other row. Their link is a
    search for the exact headline (url_kind 'search'), never presented as the article; news_item_id is null and
    paste_story_id names the pasted row. Their place was matched by code rules in the admin API (null = state-level).
    source is 'paste' for them and the feed's name (news_item.source) for the rest.

    De-duplication: one row per topic, publisher and normalised headline (lowercase letters and digits). A feed row
    wins over a pasted one (it holds the publisher's own link), then the newest story_at.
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

feed as (
    select
        md5(m.news_item_id || '|' || m.topic_slug)::text   as news_story_id,
        m.news_item_id::text                                as news_item_id,
        null::text                                          as paste_story_id,
        p.source::text                                      as source,
        m.topic_slug::text                                  as topic_slug,
        p.title::text                                       as title,
        m.match_text::text                                  as match_text,
        p.url::text                                         as url,
        'article'::text                                     as url_kind,
        p.publisher::text                                   as publisher,
        p.story_at::timestamptz                             as story_at,
        (case when p.published_at is not null then 'exact' else 'about' end)::text as story_at_precision,
        place.state_code::text                              as state_code,
        place.jurisdiction_id::text                         as jurisdiction_id,
        1                                                   as source_rank
    from matched as m
    join passed as p on p.news_item_id = m.news_item_id
    left join place on place.news_item_id = m.news_item_id
),

pasted as (
    select distinct on (ps.paste_story_id)
        md5('paste|' || ps.paste_story_id)::text            as news_story_id,
        null::text                                          as news_item_id,
        ps.paste_story_id::text                             as paste_story_id,
        'paste'::text                                       as source,
        ps.topic_slug::text                                 as topic_slug,
        ps.title::text                                      as title,
        substring(ps.title from '(?i)\m' || kw.keyword_re || '\M')::text as match_text,
        ps.url::text                                        as url,
        ps.url_kind::text                                   as url_kind,
        ps.publisher::text                                  as publisher,
        ps.story_at::timestamptz                            as story_at,
        ps.story_at_precision::text                         as story_at_precision,
        ps.state_code::text                                 as state_code,
        j.jurisdiction_id::text                             as jurisdiction_id,
        2                                                   as source_rank
    from {{ ref('stg_news_paste_story') }} as ps
    join {{ ref('curated_topics') }} as t on t.query_id = ps.topic_slug
    left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = ps.jurisdiction_id
    left join keywords as kw
        on kw.topic_slug = ps.topic_slug and ps.title ~* ('\m' || kw.keyword_re || '\M')
    order by ps.paste_story_id, length(kw.keyword) desc nulls last
),

unioned as (
    select * from feed
    union all
    select * from pasted
),

candidates as (
    select distinct on (
        u.topic_slug,
        trim(regexp_replace(lower(coalesce(u.publisher, '')), '[^a-z0-9]+', ' ', 'g')),
        trim(regexp_replace(lower(u.title), '[^a-z0-9]+', ' ', 'g'))
    )
        u.*
    from unioned as u
    order by
        u.topic_slug,
        trim(regexp_replace(lower(coalesce(u.publisher, '')), '[^a-z0-9]+', ' ', 'g')),
        trim(regexp_replace(lower(u.title), '[^a-z0-9]+', ' ', 'g')),
        u.source_rank,
        u.story_at desc nulls last,
        u.news_story_id
),

gated as (
    {{ news_gate('candidates') }}
),

-- #5603: a hate site, or the outlet of one side of a question. The same rule as core_lib.privacy.news_gate.is_excluded_source.
excluded as (
    select distinct c.news_story_id
    from candidates as c
    cross join lateral (
        select
            regexp_replace(lower(split_part(split_part(regexp_replace(c.url, '^https?://', '', 'i'), '/', 1), ':', 1)), '^www\.', '') as host,
            regexp_replace(regexp_replace(lower(trim(coalesce(c.publisher, ''))), '^(the\s+|www\.)', ''), '[^a-z0-9]+', '', 'g') as publisher_key
    ) as k
    join {{ ref('news_excluded_source') }} as x
        on k.host = x.host
        or k.host like '%.' || x.host
        or k.publisher_key in (
            regexp_replace(x.host, '[^a-z0-9]+', '', 'g'),
            regexp_replace(regexp_replace(lower(x.publisher_name), '^the\s+', ''), '[^a-z0-9]+', '', 'g')
        )
)

select
    c.news_story_id, c.news_item_id, c.topic_slug, c.title, c.match_text, c.url, c.publisher, c.story_at,
    c.state_code, c.jurisdiction_id, c.source, c.url_kind, c.story_at_precision, c.paste_story_id
from candidates as c
join gated as g on g.news_story_id = c.news_story_id
where not (g.f_url or g.f_term or g.f_name or g.f_initial or g.f_caps or g.f_school)
  and not exists (select 1 from excluded as e where e.news_story_id = c.news_story_id)
