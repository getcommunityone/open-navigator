{{ config(materialized='table', tags=['intermediate', 'jurisdictions', 'websites']) }}

/*
    intermediate.int_jurisdiction_best_website (#5738): the one website served for each jurisdiction, picked from
    everything on record (int_jurisdiction_websites). GRAIN: one row per jurisdiction_id (PK);
    a place whose only addresses were taken over has no row.

    A government often registers several .gov names, and offices register their own (jisnashville.gov is Nashville's
    justice system, readysouthtexas.gov is San Antonio's emergency office). We used to take the first .gov name
    alphabetically. Now, in order:

      1. an owner override
      2. a site that exists and is still the government's: one whose last check found no such
         host goes last, and an address that now forwards to an unrelated site is never served
      3. a site at least two sources name. Addresses that forward to the same site (jurisdiction_url_check.final_url)
         count as that site, and http/https and www. make no difference. A .gov site they agree on comes first
         (unless its name is a neighbour's: miamibeachfl.gov is on Miami's list), then a
         .gov that is just the place's own name (laceywa.gov), unless its last check found nothing there: only a government can hold one, while an old
         ci.lacey.wa.us or .org can lapse and be taken by anyone
      4. the better source (federal .gov list, then the county, league, state and mayors' lists, Wikidata, Wikipedia)
      5. the site more sources name, then one whose last check worked
*/

{%- macro site_of(url) -%}
regexp_replace(
    {%- set bare = "regexp_replace(lower(btrim(" ~ url ~ ")), '^(?:[a-z][a-z0-9+.-]*://)?(?:[^/@]*@)?(?:www\.)?', '')" %}
    case
        -- Many places share one of these hosts, each on its own page: the page is the site.
        when {{ bare }} ~ '^(sites\.google\.com|[a-z.]*facebook\.com|[a-z]{2}\.gov)/[^?#]'
            then regexp_replace({{ bare }}, '[?#].*$', '')
        else regexp_replace({{ bare }}, '[/:?#].*$', '')
    end, '/+$', '')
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
        -- A sign-in page, a bot check or a link shortener isn't where the site moved to.
        case
            when is_working and final_url !~* '^https?://(accounts\.google\.com|login\.|validate\.perfdrive\.com|(www\.)?bitly\.com|dns\.google)'
                then {{ site_of('final_url') }}
        end as lands_on,
        (coalesce(error, '') ~* '(errno -2\]|errno -5\]|name or service not known|no address associated)') as is_missing
    from {{ ref('stg_jurisdiction_url_check') }}
    where is_checked or error in ('host_blocked', 'robots')
    -- Several addresses of one site are checked in one run: one that works speaks for the site.
    order by {{ site_of('url') }}, checked_at::date desc, is_working desc, checked_at desc, url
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
            regexp_replace(
                regexp_replace(translate(lower(name), 'áàâäãéèêëíìîïóòôöõúùûüñç', 'aaaaaeeeeiiiiooooouuuunc'), '\s*\(.*$', ''),
                '\s+(city|town|village|borough|township|charter|county|parish|municipality)$', ''
            ),
            '[^a-z]', '', 'g'
        ) as name_key,
        case jurisdiction_type
            when 'municipality' then '(cityof|villageof|boroughof)?'
            when 'township'     then '(townof|townshipof)?'
            when 'county'       then '(countyof)?'
            when 'state'        then ''
        end as word_before,
        case jurisdiction_type
            when 'municipality' then '(city)?'
            when 'township'     then '(town|township|twp)?'
            when 'county'       then '(county|parish|co)?'  -- before or after, one is needed (needs_word)
            when 'state'        then ''
        end as word_after,
        -- houstontx.gov is the city's, not Houston County's: a county's own name has the county word in it.
        jurisdiction_type = 'county' as needs_word
    from {{ ref('int_jurisdictions') }}
),

-- Every .gov name that is just a place's own, by state: "peachtreecorners" + "ga".
gov_label as (
    select distinct
        c.site,
        c.jurisdiction_id,
        regexp_replace(regexp_replace(c.site, '\.gov$', ''), '[^a-z0-9]', '', 'g') as label
    from candidate as c
    where c.site like '%.gov'
),

-- A .gov that is the own name of a neighbour, not of this place (miamibeachfl.gov on Miami's list).
neighbour_gov as (
    select distinct g.jurisdiction_id, g.site
    from gov_label as g
    inner join place as me on me.jurisdiction_id = g.jurisdiction_id
    inner join place as other
        on other.state_code = me.state_code
       and other.name_key = regexp_replace(
            regexp_replace(g.label, '^(cityof|townof|villageof|countyof)', ''),
            '(city|town|village|township|twp|county)?(' || me.state_code || '|' || me.state || ')?$', ''
        )
    where me.jurisdiction_type <> 'state'
      and other.jurisdiction_type <> 'state'
      and me.name_key <> ''
      and other.name_key <> me.name_key
      and position(other.name_key in me.name_key) = 0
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
                ~ ('^' || p.word_before || '(' || p.name_key || case when p.jurisdiction_type = 'state' then '|' || p.state_code else '' end || ')' || p.word_after || '(' || p.state_code || '|' || p.state || ')?$')
            and (not p.needs_word or regexp_replace(replace(c.site, '.gov', ''), '[^a-z0-9]', '', 'g')
                ~ ('^countyof|^' || p.name_key || '(county|parish|co)')),
            false
        ) as is_own_gov,
        n.site is not null as is_neighbour,
        -- An old address someone else took over: it forwards to a site that is no government's, that doesn't carry the
        -- place's name or the old address's, and that no source names. A .gov can't lapse to a stranger.
        coalesce(
            s.lands_on <> c.site
            and c.site !~ '\.gov(/|$)'
            and position(split_part(c.site, '.', 1) in s.lands_on) = 0
            and s.lands_on !~ '\.(gov|us|mil|edu)(/|$)'
            and position(left(p.name_key, 5) in regexp_replace(s.lands_on, '[^a-z]', '', 'g')) = 0
            and not exists (select 1 from candidate as o where o.jurisdiction_id = c.jurisdiction_id and o.site = s.lands_on),
            false
        ) as is_taken_over,
        coalesce(s.lands_on, c.site) as final_site,
        coalesce(s.is_working, false) as is_working,
        coalesce(s.is_missing, false) as is_missing
    from candidate as c
    left join site_check as s on s.site = c.site
    left join neighbour_gov as n on n.jurisdiction_id = c.jurisdiction_id and n.site = c.site
    left join place as p on p.jurisdiction_id = c.jurisdiction_id and p.name_key <> ''
),

site_support as (
    select
        jurisdiction_id,
        final_site,
        count(distinct website_source) as source_count,
        min(source_rank) as best_source_rank,
        bool_or(is_own_gov) as is_own_gov,
        bool_or(is_neighbour) as is_neighbour
    from landed
    where not is_missing and not is_taken_over
    group by jurisdiction_id, final_site
),

ranked as (
    select
        l.jurisdiction_id,
        l.website_url,
        l.website_source,
        l.is_taken_over,
        coalesce(p.source_count, 1) as source_count,
        row_number() over (
            partition by l.jurisdiction_id
            order by
                (l.source_rank = 1) desc,
                l.is_taken_over,
                l.is_missing,
                case
                    when p.source_count >= 2 and l.final_site like '%.gov' and not p.is_neighbour then 1
                    when p.is_own_gov then 2
                    when p.source_count >= 2 then 3
                    else 4
                end,
                coalesce(p.best_source_rank, l.source_rank),
                coalesce(p.source_count, 1) desc,
                (l.site = l.final_site) desc,
                l.is_working desc,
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
  -- An address a stranger holds now is never served, even when it is the only one: no website is better.
  and (not is_taken_over or website_source = 'override')
