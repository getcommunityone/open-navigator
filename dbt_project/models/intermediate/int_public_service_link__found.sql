{{ config(materialized='view', tags=['intermediate', 'help']) }}

/*
intermediate.int_public_service_link__found (#5588): the best link our survey found for each (government, service).
Grain: one row per (jurisdiction_id, service). No link is guessed: every row is a link that was on the government's own
page (found_on) on the day we read it. Two parts of an address are cut. One follows a person or a visit (a mailing's code
for one inbox, an ad click, a session number). The other is Municode's pointer to one chapter (nodeId): the link says
"Municipal Code", so it opens at the front of that same code, not at the chapter on animals.

A link is kept only when it leads to
  - the government's own website; or
  - for local_code, a known code publisher, at an address that names the same place and state. Where the address gives
    no state (American Legal, municipal.codes, Municipal Code Online) or only a number (ecode360), the page the link
    was on must also be the government's own.
Best first, for local_code: the publisher's front page for the place, a page inside it that the link calls the code, a
page on the government's own site that the link calls the code, a page there that the link calls ordinances and the
address calls the code. A publisher's other books (zoning, development, meeting papers, laws not yet in the code) are
left out. For the other services the shortest label is the most general page ("Permits" before "Building Permits");
page_links.py has already left out the special ones.
A village and a town of the same name often share a website in our records. When two governments get the same address,
the city or town keeps it over the county, and two cities or towns both lose it: we can't tell whose it is.
*/

with place as (
    select
        jurisdiction_id,
        jurisdiction_type,
        state_code,
        {{ web_host('website_url') }}                       as site_host,
        {{ place_letters('name') }}                         as name_letters,
        regexp_replace(lower(name), '[^a-z]', '', 'g')      as full_letters,
        {{ link_label('name') }}                            as name_label
    from {{ ref('jurisdictions') }}
    where is_government and jurisdiction_type in ('city', 'town', 'county')
),

site_owner as (
    select site_host, min(jurisdiction_id) as first_id, max(jurisdiction_id) as last_id
    from place
    where site_host is not null
    group by site_host
),

-- "Town of Clayton" and "Village of Clayton": the same letters in the same state, one a town and one a city.
twin as (
    select state_code, name_letters
    from place
    where jurisdiction_type in ('city', 'town')
    group by state_code, name_letters
    having count(distinct jurisdiction_type) > 1
),

read_link as (
    select
        jurisdiction_id, kind, link_text, read_date, url_host, found_on_host,
        {{ without_tracking('url') }}                                       as url,
        {{ without_tracking('found_on') }}                                  as found_on
    from {{ ref('stg_jurisdiction_page_link') }}
    where kind in ('code', 'permits', 'business_license', 'trash', 'short_term_rental')
),

link as (
    select
        l.jurisdiction_id,
        case l.kind when 'code' then 'local_code' else l.kind end           as service,
        l.url,
        l.link_text,
        l.found_on,
        l.read_date,
        l.url_host,
        l.found_on_host,
        {{ link_label('l.link_text') }}                                     as label,
        regexp_replace(split_part(split_part(l.url, '?', 1), '//', 2), '^[^/]*|/+$', '', 'g')   as path,
        split_part(l.url, '?', 2)                                           as query,
        p.jurisdiction_type,
        p.state_code,
        p.site_host,
        p.name_letters,
        p.full_letters,
        p.name_label,
        {{ place_letters('l.found_on_host') }}                              as host_letters
    from read_link as l
    inner join place as p on p.jurisdiction_id = l.jurisdiction_id
),

-- Whose page the link was on. It is the government's own when it is on the website we hold for it. Our survey also read
-- older addresses of the same government: those count when the host carries the place's name and is not the website of
-- another government. A host that says "town of" is not the village's of the same name, and the other way round.
own as (
    select
        link.*,
        (
            coalesce({{ host_is_on('found_on_host', 'link.site_host') }}, false)
            or (length(link.name_letters) > 3
                and position(link.name_letters in host_letters) > 0
                and (site_owner.site_host is null
                     or (site_owner.first_id = jurisdiction_id and site_owner.last_id = jurisdiction_id)))
        )
        and not (
            twin.name_letters is not null
            and replace(host_letters, link.name_letters, ' ')
                ~ case jurisdiction_type when 'city' then 'town|twp' when 'town' then 'village|city' else '^$' end
        )                                                                   as page_is_own,
        -- the label without the place's own name: "Hernando Municipal Code" -> "municipal code"
        btrim(replace(' ' || label || ' ', ' ' || name_label || ' ', ' '))  as label_rest
    from link
    left join site_owner on site_owner.site_host = link.found_on_host
    left join twin on twin.state_code = link.state_code and twin.name_letters = link.name_letters
),

-- What a publisher's address says: the state and place it names, and whether it is that place's front page.
address as (
    select
        own.*,
        case when url_host in ('library.municode.com', 'codepublishing.com') and path ~* '^/[a-z]{2}/[^/]+'
                then upper(split_part(path, '/', 2))
            when url_host = 'mtas.tennessee.edu' then 'TN'
        end                                                                 as address_state,
        case
            when url_host in ('library.municode.com', 'codepublishing.com') and path ~* '^/[a-z]{2}/[^/]+'
                then split_part(path, '/', 3)
            when url_host = 'codelibrary.amlegal.com' and path like '/codes/%'
                then split_part(path, '/', 3)
            when url_host = 'mtas.tennessee.edu' and path like '/code/municipal-code-%'
                then replace(path, '/code/municipal-code-', '')
            when url_host like '%.municipal.codes' or url_host like '%.municipalcodeonline.com'
                then split_part(url_host, '.', 1)
        end                                                                 as address_place,
        case
            when url_host like '%.municipal.codes'
                then path ~ '^(/[A-Za-z]+)?$' and query = ''
            when url_host like '%.municipalcodeonline.com'
                then path in ('', '/book') and query in ('', 'type=ordinances')
            when url_host = 'mtas.tennessee.edu'
                then path ~ '^/code/municipal-code-[a-z-]+$'
            when url_host = 'library.municode.com'
                then path ~* '^/[a-z]{2}/[^/]+(/codes/[^/]+)?$' and query = ''
            when url_host = 'codepublishing.com'
                then path ~* '^/[a-z]{2}/[^/]+$' and query = ''
            when url_host = 'codelibrary.amlegal.com'
                then path ~ '^/codes/[^/]+(/latest(/overview|/[^/]+/0-0-0-1)?)?$' and path !~ '_(min|zon|res|pol)'
            when url_host = 'ecode360.com'
                then path ~ '^/[A-Za-z]{2}[0-9]{4}(/home|/index)?$'
            else false
        end                                                                 as is_front_page,
        -- one of the publisher's other books: zoning, a development code, a charter alone, meeting papers ("munidocs"),
        -- laws passed but not yet in the code ("ordinances", eCode360's "laws")
        case url_host
            when 'library.municode.com'
                then path !~* '^/[a-z]{2}/[^/]+(/codes(/[^/]+)?|/code_of_ordinances)?$'
                     or path ~* '/codes/(?!compilation)[^/]*(zoning|land_|development|subdivision|parking|building|design|charter$)'
            when 'ecode360.com'
                then path !~ '^/([0-9]+|[A-Za-z]{2}[0-9]{4}(/home|/index)?)$'
            else false
        end                                                                 as is_another_book
    from own
),

checked as (
    select
        address.*,
        case
            when is_another_book then false
            when url_host = 'ecode360.com'
                -- XX1234: two letters of the place's name and a number; a number alone is a page inside a code
                then page_is_own
                     and (path ~ '^/[0-9]+$'
                          or (path ~ '^/[A-Za-z]{2}[0-9]{4}(/|$)'
                              and lower(substr(path, 2, 2)) in (left(name_letters, 2), left(full_letters, 2))))
            when address_place is null then false
            else case when address_state is null then page_is_own else address_state = state_code end
                 and length(name_letters) > 2
                 and position(name_letters in {{ place_letters('address_place') }}) > 0
                 -- a city's page that links its county's code does not give the city's own
                 and (jurisdiction_type = 'county' or address_place !~* 'county|parish' or address_place ~* 'city'
                      or full_letters ~ 'county|parish')
        end                                                                 as names_the_place,
        -- not a page there that only passes the reader on to another address ("intermediate.asp?link=https://...")
        -- nor an address our survey put together wrong until December 2026, the same folders twice ("/hall/hall/code.php")
        page_is_own and coalesce({{ host_is_on('url_host', 'found_on_host') }}, false)
            and query !~* 'https?(:|%3a)' and path !~ '^(/.+)\1/'           as is_own_site,
        -- every word is one a code's front page uses, and one of them says code or ordinances; "read the ordinance" is
        -- one law
        label_rest ~ '^((a|the|our|of|and|s|view|read|see|online|current|official|search|browse|city|town|village|borough|township|county|parish|municipal|muni|charter|codified|revised|general|codes?|codebook|book|ordinances?|laws|library|ecode|ecode360|municode)( |$))+$'
            and label_rest ~ '\m(codes?|codebook|codified|ordinances?|ecode|ecode360|municode)\M'
            and label_rest !~ '^((a|the|our|view|read|see) )+ordinance$'    as label_is_code
    from address
),

ranked as (
    select
        checked.*,
        case
            when service <> 'local_code' then case when is_own_site then 1 end
            when names_the_place and is_front_page then 1
            when names_the_place and label_is_code then 2
            -- an own page must say whose code it is, not only "Code" (often code enforcement). /2026/03/ is a dated post;
            -- /2001/ alone is a page number.
            when is_own_site and label_is_code
                 and path !~* 'enforce|ethic|epay|under-construction|/news|calendar|agenda|minutes|update|amend|zoning|/(19|20)[0-9]{2}/[0-9]{1,2}/'
                then case
                    when label ~ '\m(codes?|codebook|codified)\M'
                         and label ~ '\m(ordinances?|municipal|city|town|village|borough|township|county|parish|codified|revised|charter|book)\M' then 3
                    -- "Ordinances" -> /147/Code-of-Ordinances
                    when path ~* 'codes?[-_]?of[-_]?ordinance|(municipal|city|town|village|county|borough|township)[-_]?codes?([-_/.]|$)' then 4
                end
        end                                                                 as fit,
        -- without Municode's pointer to one chapter, so the link opens at the front of the code
        case when url_host = 'library.municode.com' then split_part(url, '?', 1) else url end           as portal_url,
        case when url_host = 'library.municode.com' then '' else query end                              as portal_query
    from checked
),

best as (
    select distinct on (jurisdiction_id, service) *
    from ranked
    where fit is not null
    order by
        jurisdiction_id, service, fit, label_is_code desc,
        case when service <> 'local_code' then array_length(string_to_array(label, ' '), 1) end,
        length(portal_url), portal_url, url
),

claimed as (
    select
        best.*,
        count(*) filter (where jurisdiction_type <> 'county') over same_address     as cities_and_towns,
        count(*) over same_address                                                  as governments
    from best
    window same_address as (partition by service, url_host, lower(path), portal_query)
)

select
    jurisdiction_id::text                                                   as jurisdiction_id,
    service::text                                                           as service,
    -- the link's own label, when it says what the page is ("Municipal Code"); null for "here" or a bare address
    case when service <> 'local_code' or label_is_code then {{ link_name('link_text') }} end::text as service_name,
    portal_url::text                                                        as portal_url,
    found_on::text                                                          as source_url,
    read_date::date                                                         as checked_date,
    state_code::text                                                        as state_code
from claimed
where governments = 1 or (jurisdiction_type <> 'county' and cities_and_towns = 1)
