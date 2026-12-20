{{ config(
    materialized='table',
    tags=['marts', 'news'],
    indexes=[{'columns': ['jurisdiction_id', 'story_at'], 'type': 'btree'}]
) }}

/*
    place_local_news (#4916): the local government stories from each place's own local news site, served on its
    Local News tab. Grain: one row per news_item_id and jurisdiction_id. PK place_local_news_id =
    md5(news_item_id | jurisdiction_id).

    A story is here when:
      1. it came from an Internet Archive local news site (stg_news_item.source = 'ia_local_news', #4896) that
         serves one city or town (int_ia_local_news_site__place), and
      2. its headline names a local government body, action or public service, as whole words (the free rule
         below; no paid screen): a council, board, mayor or vote; a budget, tax or zoning; or a public service such
         as parks, transit, sidewalks or the library. match_text is the first such word, kept as the evidence.
      3. it passes news_gate, the same headline gate as news_story (no given name, initial, withheld term or
         all-capitals headline; topic_slug is 'local-news', which is not a school topic).
    Sports, obituaries and opinion pages are left out by their path. The API runs the private-name gate again
    when it serves, like every other news story. Headlines only; no article text is held.
    story_at_precision: 'exact' when the URL dates the story, else 'about' (the day a saved homepage first listed it).
*/

with outlet_names as (
    select distinct on (host)
        regexp_replace(lower(split_part(regexp_replace(o.website_url, '^https?://', ''), '/', 1)), '^www\.', '') as host,
        o.outlet_name
    from (
        select
            regexp_replace(lower(split_part(regexp_replace(website_url, '^https?://', ''), '/', 1)), '^www\.', '') as host,
            website_url,
            outlet_name
        from {{ ref('news_outlet') }}
        where website_url is not null
          and outlet_name is not null
          and outlet_name <> ''
    ) as o
    order by host, o.outlet_name
),

outlet_stories as (
    select
        n.news_item_id,
        sp.jurisdiction_id,
        sp.site_key,
        -- Patch puts its morning newsletter's prefix on a copy of a story ("🌱 Patch AM: …"): the headline is the rest.
        regexp_replace(s.title, '^\W*Patch (AM|PM):\s*', '')  as title,
        s.url,
        s.archive_url,
        s.author,
        s.published_at,
        s.story_at,
        coalesce(outlet.outlet_name, site.home_site_name, sp.site_key)  as publisher
    from {{ ref('stg_news_item') }} as s
    join {{ ref('news_item') }} as n on n.url = s.url
    join {{ ref('int_ia_local_news_site__place') }} as sp on sp.site_key = s.outlet_key
    left join {{ ref('stg_ia_local_news__site') }} as site on site.site_key = sp.site_key
    left join outlet_names as outlet on outlet.host = split_part(sp.site_key, '/', 1)
    where s.source = 'ia_local_news'
      and s.title is not null
      -- Exclude proprietary competitors (owner, 2026-12-20, #4962); openpublica.com is allowed.
      and split_part(s.outlet_key, '/', 1) not in (
          'patch.com', 'americansentiment.com', 'prophecygov.com', 'groundvue.org',
          'uslege.ai', 'myhamlet.com', 'govwell.com', 'citizenportal.ai',
          'mytownview.com', 'aware-lens.com', 'fiscalnote.com', 'civictally.com'
      )
      and s.url !~* '/(sports?|obituar(y|ies)|obits|opinion|letters|entertainment|lifestyle|food|recipes|weather|puzzles|games)(/|$)'
),

matched as (
    select
        o.*,
        (regexp_match(
            o.title,
            '\m(city council|town council|county council|council(wo)?m[ae]n|council members?|councilors?|council|'
            || 'county commission(ers?)?|commissioners?|commission|'
            || 'board of (supervisors|education|aldermen|selectmen|commissioners|trustees|health|zoning appeals)|'
            || 'school board|selectboard|select board|aldermen|alderman|mayor|vice mayor|city manager|'
            || 'county manager|county executive|county judge|town manager|town meeting|city hall|county officials|'
            || 'ordinances?|resolutions?|zoning|rezon(e|es|ed|ing)|annex(es|ed|ation)?|budgets?|millage|'
            || 'property tax(es)?|tax rate|sales tax|levy|bonds? (issue|measure|referendum)|referendum|'
            || 'public hearing|planning (board|commission)|legislators?|legislature|sheriff|police chief|'
            || 'fire chief|superintendent|moratorium|permits?|votes|voted|voting|vote (to|on)|approves|approved|'
            || 'denies|denied|tables|tabled|elections?|ballot|'
            || 'board|district attorney|school district|city schools|county schools|animal shelter|librar(y|ies)|'
            || 'parks?|public works|utilit(y|ies)|water (main|system|rates?)|sewer|stormwater|sidewalks?|'
            || 'safer streets|streetscape|repaving|road (work|repairs?|construction)|bike lanes?|transit|'
            || 'bus routes?|housing authority|affordable housing|groundbreaking|breaks ground)\M',
            'i'
        ))[1] as match_text
    from outlet_stories as o
),

candidates as (
    select distinct on (m.news_item_id, m.jurisdiction_id)
        md5(m.news_item_id || '|' || m.jurisdiction_id)::text                    as news_story_id,
        m.news_item_id,
        m.jurisdiction_id,
        m.site_key,
        m.title,
        m.match_text,
        m.url,
        m.archive_url,
        m.author,
        m.publisher,
        m.story_at,
        (case when m.published_at is not null then 'exact' else 'about' end)    as story_at_precision,
        'local-news'::text                                                      as topic_slug,
        j.state_code,
        j.state_name
    from matched as m
    join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = m.jurisdiction_id
    where m.match_text is not null
    order by m.news_item_id, m.jurisdiction_id, m.story_at
),

gated as (
    {{ news_gate('candidates') }}
)

select
    c.news_story_id::text           as place_local_news_id,
    c.news_item_id::text            as news_item_id,
    c.jurisdiction_id::text         as jurisdiction_id,
    c.site_key::text                as site_key,
    c.title::text                   as title,
    c.match_text::text              as match_text,
    c.url::text                     as url,
    c.archive_url::text             as archive_url,
    c.author::text                  as author,
    c.publisher::text               as publisher,
    c.story_at::timestamptz         as story_at,
    c.story_at_precision::text      as story_at_precision,
    c.state_code::text              as state_code,
    c.state_name::text              as state
from candidates as c
join gated as g on g.news_story_id = c.news_story_id
where not (g.f_url or g.f_term or g.f_name or g.f_initial or g.f_caps or g.f_school)
