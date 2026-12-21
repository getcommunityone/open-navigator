{{ config(materialized='table', tags=['intermediate', 'news']) }}

/*
    The one place each Internet Archive local news site serves (#4896). Grain: one row per site_key.
    Four rules, tried in this order; the first that names exactly one city or town wins:
      news_outlet_seed  curated home_jurisdiction_id in seeds/news_outlet.csv, matched by bare host (#4976).
      patch_path        a Patch town page, patch.com/<state>/<town>: (excluded as a competitor, #4962).
      jsonld_address    the homepage's JSON-LD address: addressRegion (a state code or name) and addressLocality.
      title_city_state  "City, ST" or "City, State" in the homepage title, then og:site_name, then description.
    A name is the jurisdiction's name without a trailing city/town/village/township/borough. When a name fits a
    city and a town, the city is taken; two of the same kind fit, the site gets no place. Never guessed.
    Sites with no match get no row.
*/

with places as (
    select
        j.jurisdiction_id,
        j.state_code,
        lower(j.state_name)                                                                     as state_lower,
        regexp_replace(lower(j.state_name), '[^a-z0-9]+', '-', 'g')                             as state_slug,
        lower(j.name)                                                                           as name_exact,
        lower(regexp_replace(j.name, '\s+(city|town|village|township|charter township|borough)$', '', 'i')) as name_lower,
        case j.jurisdiction_type when 'city' then 1 else 2 end                                  as type_rank
    from {{ ref('jurisdictions') }} as j
    where j.jurisdiction_type in ('city', 'town')
      and j.name !~* '\mCCD$'
),

states as (
    select distinct state_code, state_lower, state_slug from places
),

sites as (
    select
        s.*,
        coalesce(
            regexp_match(s.home_title,       '([A-Z][A-Za-z.''-]+(?: [A-Z][A-Za-z.''-]+){0,3}),\s*([A-Z]{2}|[A-Z][a-z]+(?: [A-Z][a-z]+)?)\M'),
            regexp_match(s.home_site_name,   '([A-Z][A-Za-z.''-]+(?: [A-Z][A-Za-z.''-]+){0,3}),\s*([A-Z]{2}|[A-Z][a-z]+(?: [A-Z][a-z]+)?)\M'),
            regexp_match(s.home_description, '([A-Z][A-Za-z.''-]+(?: [A-Z][A-Za-z.''-]+){0,3}),\s*([A-Z]{2}|[A-Z][a-z]+(?: [A-Z][a-z]+)?)\M')
        ) as city_state
    from {{ ref('stg_ia_local_news__site') }} as s
    -- Exclude proprietary competitors (owner, 2026-12-20, #4962); openpublica.com is allowed.
    where split_part(s.site_key, '/', 1) not in (
        'patch.com', 'americansentiment.com', 'prophecygov.com', 'groundvue.org',
        'uslege.ai', 'myhamlet.com', 'govwell.com', 'citizenportal.ai',
        'mytownview.com', 'aware-lens.com', 'fiscalnote.com', 'civictally.com'
    )
      and split_part(s.site_key, '/', 1) !~* '\.(patch\.com|americansentiment\.com|prophecygov\.com|groundvue\.org|uslege\.ai|myhamlet\.com|govwell\.com|citizenportal\.ai|mytownview\.com|aware-lens\.com|fiscalnote\.com|civictally\.com)$'
),

curated_outlets as (
    select
        regexp_replace(lower(split_part(regexp_replace(o.website_url, '^https?://', ''), '/', 1)), '^www\.', '') as host,
        o.home_jurisdiction_id as jurisdiction_id
    from {{ ref('news_outlet') }} as o
    where o.home_jurisdiction_id is not null
      and o.home_jurisdiction_id <> ''
      and o.website_url is not null
),

candidates as (
    -- news_outlet_seed: explicit curated outlet -> home place (#4976)
    select
        s.site_key, p.jurisdiction_id,
        1 as type_rank,
        0 as rule_rank, 'news_outlet_seed'::text as match_basis
    from sites as s
    join curated_outlets as co
        on co.host = split_part(s.site_key, '/', 1)
    join places as p
        on p.jurisdiction_id = co.jurisdiction_id

    union all
    -- patch_path: words run together or hyphenated, and a trailing state code dropped ("concord-ca")
    select
        s.site_key, p.jurisdiction_id,
        p.type_rank + case when regexp_replace(p.name_exact, '[^a-z0-9]+', '', 'g') = s.patch_key then 0 else 2 end as type_rank,
        1 as rule_rank, 'patch_path'::text as match_basis
    from (
        select s.*, st.state_code,
               regexp_replace(regexp_replace(s.patch_town_slug, '-' || lower(st.state_code) || '$', ''), '[^a-z0-9]+', '', 'g') as patch_key
        from sites as s
        join states as st on st.state_slug = s.patch_state_slug
        where s.patch_town_slug is not null
    ) as s
    join places as p
        on p.state_code = s.state_code
        and s.patch_key in (regexp_replace(p.name_exact, '[^a-z0-9]+', '', 'g'),
                            regexp_replace(p.name_lower, '[^a-z0-9]+', '', 'g'))

    union all
    -- jsonld_address
    select
        s.site_key, p.jurisdiction_id,
        p.type_rank + case when p.name_exact = lower(btrim(s.home_locality)) then 0 else 2 end,
        2, 'jsonld_address'
    from sites as s
    join states as st
        on upper(btrim(s.home_region)) = st.state_code or lower(btrim(s.home_region)) = st.state_lower
    join places as p
        on p.state_code = st.state_code
        and lower(btrim(s.home_locality)) in (p.name_exact, p.name_lower)
    where s.home_locality is not null

    union all
    -- title_city_state
    select
        s.site_key, p.jurisdiction_id,
        p.type_rank + case when p.name_exact = lower(s.city_state[1]) then 0 else 2 end,
        3, 'title_city_state'
    from sites as s
    join states as st
        on s.city_state[2] = st.state_code or lower(s.city_state[2]) = st.state_lower
    join places as p
        on p.state_code = st.state_code
        and lower(s.city_state[1]) in (p.name_exact, p.name_lower)
    where s.city_state is not null
),

best_type as (
    select c.*, min(type_rank) over (partition by site_key, rule_rank) as best_rank
    from candidates as c
),

rule_hits as (
    select site_key, rule_rank, match_basis, min(jurisdiction_id) as jurisdiction_id, count(*) as fits
    from best_type
    where type_rank = best_rank
    group by site_key, rule_rank, match_basis
)

select distinct on (site_key)
    site_key::text         as site_key,
    jurisdiction_id::text  as jurisdiction_id,
    match_basis::text      as match_basis
from rule_hits
where fits = 1
order by site_key, rule_rank
