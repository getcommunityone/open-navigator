{{ config(materialized='table', tags=['intermediate', 'jurisdictions', 'websites']) }}

/*
    intermediate.int_jurisdiction_best_website (#5738): the one website served for each jurisdiction, picked from
    everything on record (int_jurisdiction_websites). GRAIN: one row per jurisdiction_id (PK).

    A government often registers several .gov names, and offices register their own (jisnashville.gov is Nashville's
    justice system, readysouthtexas.gov is San Antonio's emergency office). We used to take the first .gov name
    alphabetically. Now, in order:

      1. an owner override
      2. a site that exists: one whose last check found no such host goes last
      3. a site at least two sources name. Addresses that forward to the same site (jurisdiction_url_check.final_url)
         count as that site, and http/https and www. make no difference
      4. the better source (federal .gov list, then the county, league, state and mayors' lists, Wikidata, Wikipedia)
      5. the site more sources name, then one whose last check worked
*/

{%- macro site_of(url) -%}
regexp_replace(lower(substring(btrim({{ url }}) from '^(?:[A-Za-z][A-Za-z0-9+.-]*://)?(?:[^/@]*@)?([^/:?#]+)')), '^www\.', '')
{%- endmacro %}

with candidate as (
    select
        jurisdiction_id,
        website_url,
        website_source,
        {{ site_of('website_url') }} as site,
        case website_source
            when 'override'        then 1
            when 'gsa'             then 2
            when 'naco'            then 3
            when 'nces_directory'  then 4
            when 'league'          then 5
            when 'state_directory' then 6
            when 'uscm'            then 7
            when 'wikidata'        then 8
            when 'wikipedia'       then 9
            when 'owner_lookup'    then 10
            when 'census_cog'      then 11  -- #2872: fills gaps only
            else 99
        end as source_rank
    from {{ ref('int_jurisdiction_websites') }}
    where jurisdiction_id is not null
      and website_url is not null
),

-- What each site last answered, whichever place it was checked for.
site_check as (
    select distinct on ({{ site_of('url') }})
        {{ site_of('url') }} as site,
        is_working,
        case when is_working then {{ site_of('final_url') }} end as lands_on,
        (coalesce(error, '') ~* '(errno -2\]|errno -5\]|name or service not known|no address associated)') as is_missing
    from {{ ref('stg_jurisdiction_url_check') }}
    where is_checked
    order by {{ site_of('url') }}, checked_at desc, url
),

landed as (
    select
        c.*,
        coalesce(s.lands_on, c.site) as final_site,
        coalesce(s.is_working, false) as is_working,
        coalesce(s.is_missing, false) as is_missing
    from candidate as c
    left join site_check as s on s.site = c.site
),

site_support as (
    select
        jurisdiction_id,
        final_site,
        count(distinct website_source) as source_count,
        min(source_rank) as best_source_rank
    from landed
    where not is_missing
    group by jurisdiction_id, final_site
),

ranked as (
    select
        l.jurisdiction_id,
        l.website_url,
        l.website_source,
        coalesce(p.source_count, 1) as source_count,
        row_number() over (
            partition by l.jurisdiction_id
            order by
                (l.source_rank = 1) desc,
                l.is_missing,
                (coalesce(p.source_count, 1) >= 2) desc,
                coalesce(p.best_source_rank, l.source_rank),
                coalesce(p.source_count, 1) desc,
                l.is_working desc,
                (l.site = l.final_site) desc,
                l.source_rank,
                l.website_url
        ) as rn
    from landed as l
    left join site_support as p
        on p.jurisdiction_id = l.jurisdiction_id
       and p.final_site = l.final_site
)

select
    jurisdiction_id::text       as jurisdiction_id,
    website_url::text           as website_url,
    website_source::text        as website_source,
    source_count::integer       as source_count
from ranked
where rn = 1
