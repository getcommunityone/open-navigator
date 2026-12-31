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
      1. it came from a local news site that serves one city or town (int_ia_local_news_site__place), found either
         on an Internet Archive saved homepage (stg_news_item.source = 'ia_local_news', #4896; outlet_key is the
         site's host) or in the paper's own feed (source = 'outlet_rss', #5673; outlet_key is the feed seed's, and
         news_outlet.website_url gives the host). archive_url is null for a feed story.
      2. it reports a local government acting: Jev's headline screen says so (stg_jev__news_headline_screen
         .is_local_government_action, #5024, the same gate as news_story) or, when Jev has not answered for the link,
         the free word rule local_government_headline does (#5673), or local_public_service_headline does: a road, a
         public building or a service a government runs (#5823). A Jev answer always wins over the rules.
         match_text is the first local government word in the headline when present, kept as optional highlight
         evidence (nullable).
      3. it passes news_gate, the same headline gate as news_story (no given name, initial, withheld term or
         all-capitals headline; topic_slug is 'local-news', which is not a school topic), and its headline says
         nothing that is kept off pages made for everyone (not_for_a_general_audience_regex).
    A story a person added to one town (ingestion.news.add_place_story, #5796) is here too, with site_key
    'place_pick': rule 1 and rule 2 are not asked, rule 3 is, and its town is the one the person named.
    jurisdiction_id is assigned by matching the headline against exact county, city, and town names in the outlet's
    state (#5015; counties rank before cities/towns; exact names only so "Maryland City" never matches "Maryland";
    city names followed by County/Parish/Borough are skipped). When no place in the state is named in the headline,
    jurisdiction_id falls back to the outlet's home place (int_ia_local_news_site__place), unless the headline names
    another state (headline_names_other_state, #5243); then the story is left out: it isn't about this place.
    Sports, obituaries and opinion pages are left out by their path. The API runs the private-name gate again
    when it serves, like every other news story. Headlines only; no article text is held.
    story_at_precision: 'exact' when the URL or the feed dates the story, else 'about' (the day we first saw it
    listed). A link found both ways keeps a dated row.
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

outlet_names as (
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

-- the papers' own feeds carry the feed seed's outlet_key; the site they are is their website's host (#5673)
feed_outlets as (
    select
        outlet_key,
        regexp_replace(lower(split_part(regexp_replace(website_url, '^https?://', ''), '/', 1)), '^www\.', '') as host
    from {{ ref('news_outlet') }}
    where website_url is not null
),

outlet_stories as (
    select
        n.news_item_id,
        sp.jurisdiction_id                           as home_jurisdiction_id,
        jh.state_code                                as home_state_code,
        jh.state_name                                as home_state_name,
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
    left join screened on screened.news_item_id = n.news_item_id
    left join feed_outlets as feed on s.source = 'outlet_rss' and feed.outlet_key = s.outlet_key
    join {{ ref('int_ia_local_news_site__place') }} as sp on sp.site_key = coalesce(feed.host, s.outlet_key)
    join {{ ref('jurisdictions') }} as jh on jh.jurisdiction_id = sp.jurisdiction_id
    left join {{ ref('stg_ia_local_news__site') }} as site on site.site_key = sp.site_key
    left join outlet_names as outlet on outlet.host = split_part(sp.site_key, '/', 1)
    where s.source in ('ia_local_news', 'outlet_rss')
      and s.title is not null
      -- Jev's answer when there is one, else the free word rules.
      and coalesce(
          screened.is_local_government_action,
          {{ local_government_headline('s.title') }} or {{ local_public_service_headline('s.title') }}
      )
      and s.title !~* '{{ not_for_a_general_audience_regex() }}'
      -- Exclude proprietary competitors (owner, 2026-12-20, #4962); openpublica.com is allowed.
      and split_part(sp.site_key, '/', 1) not in (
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

county_hits as (
    select
        m.news_item_id,
        m.site_key,
        m.home_jurisdiction_id,
        j.jurisdiction_id,
        j.name                                       as matched_name,
        1                                            as match_rank,
        length(j.name)                               as name_len,
        position(lower(j.name) in lower(m.title))    as pos
    from matched as m
    join {{ ref('jurisdictions') }} as j
        on j.state_code = m.home_state_code
        and j.jurisdiction_type = 'county'
        and m.title ~* ('\m' || regexp_replace(j.name, '([.^$*+?()\[\]{}|\\])', '\\\1', 'g') || '\M')
),

city_hits as (
    select
        m.news_item_id,
        m.site_key,
        m.home_jurisdiction_id,
        j.jurisdiction_id,
        case
            when j.name ~* '^([a-z][a-z .]+)-[a-z][a-z .]+\s+county$'
            then regexp_replace(j.name, '^([a-z][a-z .]+)-.*$', '\1', 'i')
            else j.name
        end                                          as matched_name,
        2                                            as match_rank,
        length(
            case
                when j.name ~* '^([a-z][a-z .]+)-[a-z][a-z .]+\s+county$'
                then regexp_replace(j.name, '^([a-z][a-z .]+)-.*$', '\1', 'i')
                else j.name
            end
        )                                            as name_len,
        position(
            lower(
                case
                    when j.name ~* '^([a-z][a-z .]+)-[a-z][a-z .]+\s+county$'
                    then regexp_replace(j.name, '^([a-z][a-z .]+)-.*$', '\1', 'i')
                    else j.name
                end
            ) in lower(m.title)
        )                                            as pos
    from matched as m
    join {{ ref('jurisdictions') }} as j
        on j.state_code = m.home_state_code
        and j.jurisdiction_type in ('city', 'town', 'consolidated_city_county')
        and j.name !~* '\mCCD$'
        and length(j.name) >= 4
        and lower(j.name) <> lower(m.home_state_name)
        and m.title ~* (
            '\m' || regexp_replace(
                case
                    when j.name ~* '^([a-z][a-z .]+)-[a-z][a-z .]+\s+county$'
                    then regexp_replace(j.name, '^([a-z][a-z .]+)-.*$', '\1', 'i')
                    else j.name
                end,
                '([.^$*+?()\[\]{}|\\])', '\\\1', 'g'
            )
            || '\M(?!\s+(county|parish|borough)\M)'
        )
        and not exists (
            select 1
            from county_hits as c
            where c.news_item_id = m.news_item_id
              and c.site_key = m.site_key
              and lower(c.matched_name) = lower(j.name) || ' county'
        )
),

headline_place as (
    select distinct on (h.news_item_id, h.site_key)
        h.news_item_id,
        h.site_key,
        h.jurisdiction_id
    from (
        select * from county_hits
        union all
        select * from city_hits
    ) as h
    order by
        h.news_item_id,
        h.site_key,
        h.match_rank,
        h.pos,
        h.name_len desc,
        (h.jurisdiction_id <> h.home_jurisdiction_id),
        h.jurisdiction_id
),

reassigned as (
    select
        m.*,
        coalesce(hp.jurisdiction_id, m.home_jurisdiction_id) as jurisdiction_id
    from matched as m
    left join headline_place as hp
        on hp.news_item_id = m.news_item_id
        and hp.site_key = m.site_key
    where hp.jurisdiction_id is not null
       or not {{ headline_names_other_state('m.title', 'm.home_state_code') }}
),

-- One story a person added to this town (#5796). They chose it, so the government word rule is not asked; the
-- content-safety words here and news_gate below still are.
picks as (
    select
        n.news_item_id,
        p.jurisdiction_id,
        'place_pick'::text                                                      as site_key,
        p.title,
        null::text                                                              as match_text,
        p.url,
        null::text                                                              as archive_url,
        null::text                                                              as author,
        p.publisher,
        p.published_at                                                          as story_at,
        p.published_at
    from {{ ref('stg_news_item__place_pick') }} as p
    join {{ ref('news_item') }} as n on n.url = p.url
    where p.title is not null
      and p.published_at is not null
      and p.title !~* '{{ not_for_a_general_audience_regex() }}'
),

stories as (
    select news_item_id, jurisdiction_id, site_key, title, match_text, url, archive_url, author, publisher, story_at,
           published_at
    from reassigned
    union all
    select news_item_id, jurisdiction_id, site_key, title, match_text, url, archive_url, author, publisher, story_at,
           published_at
    from picks
),

candidates as (
    select distinct on (r.news_item_id, r.jurisdiction_id)
        md5(r.news_item_id || '|' || r.jurisdiction_id)::text                    as news_story_id,
        r.news_item_id,
        r.jurisdiction_id,
        r.site_key,
        r.title,
        r.match_text,
        r.url,
        r.archive_url,
        r.author,
        r.publisher,
        r.story_at,
        (case when r.published_at is not null then 'exact' else 'about' end)    as story_at_precision,
        'local-news'::text                                                      as topic_slug,
        j.state_code,
        j.state_name
    from stories as r
    join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = r.jurisdiction_id
    -- a story its own paper also carries keeps the paper's row
    order by r.news_item_id, r.jurisdiction_id, (r.site_key = 'place_pick'), (r.published_at is null), r.story_at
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
