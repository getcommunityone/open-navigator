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
         count as that site, and http/https and www. make no difference. A .gov site they agree on comes first, then a
         .gov that is just the place's own name (laceywa.gov), unless its last check found nothing there: only a government can hold one, while an old
         ci.lacey.wa.us or .org can lapse and be taken by anyone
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
        coalesce(status_code in (401, 403, 406, 409, 429) or error in ('host_blocked', 'robots'), false) as is_refused,
        case when is_working then {{ site_of('final_url') }} end as lands_on,
        (coalesce(error, '') ~* '(errno -2\]|errno -5\]|name or service not known|no address associated)') as is_missing
    from {{ ref('stg_jurisdiction_url_check') }}
    where is_checked or error in ('host_blocked', 'robots')
    order by {{ site_of('url') }}, checked_at desc, url
),

-- The place's own name, and the words its kind of place adds: "tulsa" for a city, "cook" + county for a county.
-- A state's is its name or its letters (alabama.gov, tn.gov).
place as (
    select
        jurisdiction_id,
        jurisdiction_type,
        lower(state_code) as state_code,
        regexp_replace(lower(state), '[^a-z]', '', 'g') as state,
        regexp_replace(
            regexp_replace(lower(name), '\s+(city|town|village|borough|township|charter|county|parish|municipality)$', ''),
            '[^a-z]', '', 'g'
        ) as name_key,
        case jurisdiction_type
            when 'municipality' then '(cityof)?'
            when 'township'     then '(townof|townshipof)?'
            when 'county'       then '(countyof)?'
            when 'state'        then ''
        end as word_before,
        case jurisdiction_type
            when 'municipality' then '(city)?'
            when 'township'     then '(town|township|twp)?'
            when 'county'       then '(county|parish|co)'
            when 'state'        then ''
        end as word_after
    from {{ ref('int_jurisdictions') }}
    where jurisdiction_type in ('municipality', 'township', 'county', 'state')
),

landed as (
    select
        c.*,
        coalesce(
            -- Not checked yet, or a site that refuses our check, still counts: only one that doesn't answer is out.
            -- A state's portal is slow to answer us, so there it is enough that the host exists.
            (s.site is null or s.is_working or s.is_refused
                or (p.jurisdiction_type = 'state' and not coalesce(s.is_missing, false)))
            and c.site like '%.gov'
            and regexp_replace(regexp_replace(c.site, '\.gov$', ''), '[^a-z0-9]', '', 'g')
                ~ ('^' || p.word_before || '(' || p.name_key || case when p.jurisdiction_type = 'state' then '|' || p.state_code else '' end || ')' || p.word_after || '(' || p.state_code || '|' || p.state || ')?$'),
            false
        ) as is_own_gov,
        coalesce(s.lands_on, c.site) as final_site,
        coalesce(s.is_working, false) as is_working,
        coalesce(s.is_missing, false) as is_missing
    from candidate as c
    left join site_check as s on s.site = c.site
    left join place as p on p.jurisdiction_id = c.jurisdiction_id and p.name_key <> ''
),

site_support as (
    select
        jurisdiction_id,
        final_site,
        count(distinct website_source) as source_count,
        min(source_rank) as best_source_rank,
        bool_or(is_own_gov) as is_own_gov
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
                case
                    when p.source_count >= 2 and l.final_site like '%.gov' then 1
                    when p.is_own_gov then 2
                    when p.source_count >= 2 then 3
                    else 4
                end,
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
