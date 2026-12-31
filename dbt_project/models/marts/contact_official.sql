{{
  config(
    materialized='table',
    on_schema_change='fail',
    contract={'enforced': true},
    tags=['marts', 'officials', 'api'],
    unique_key='id',
    indexes=[
      {'columns': ['id'], 'unique': True},
      {'columns': ['state_code'], 'type': 'btree'},
      {'columns': ['is_current'], 'type': 'btree'},
      {'columns': ["full_name gin_trgm_ops"], 'type': 'gin'},
      {'columns': ["title gin_trgm_ops"], 'type': 'gin'}
    ]
  )
}}

/*
public.contact_official — API-ready current government officials.

Single source of truth for officials search, consumed by the API (repointing
off the legacy gold parquet at data/gold/states/<ST>/contact_official.parquet,
produced by ingestion.openstates.export_legislators_to_gold). The previous
public.contact_official table was dropped by migration 052 and is rebuilt here
as a proper warehouse mart.

GRAIN: one row per official×role (PK id = the OCD membership id). Includes
mayors, council members, and legislators — ALL current memberships, not just
legislative chambers (the legacy parquet export wrongly filtered to upper/lower/
legislature, excluding mayors).

Lineage:
  bronze.bronze_officials_openstates (ingestion.openstates.officials)
    -> stg_openstates__official  (clean/cast, derive state_code + state + title,
                                  drop jurisdiction-less committee memberships)
    -> contact_official          (this mart)

Third leg (#2480): CivicPatch / CivicMirror Civic-Data (CC0) county, municipal and school-board officeholders
  bronze.bronze_officials_civicpatch_* (ingestion.civicpatch.civic_data) -> stg_civicpatch__official.
  id = 'civicpatch:' || membership_id; office = county | government | school_board from the tier.

Fourth leg (#2520): Texas Municipal League directory city officials -> stg_tml__official. id = 'tml:' || individual id.

Fifth leg (#2554): Alabama county officeholders from the Secretary of State -> stg_al_sos__office. id = 'al_sos:' || office id.

Sixth leg (#3052): council, commission and board members read from each government's own website
  -> int_official_page__council. id = 'official_page:' || md5. It fills gaps only: a place where another source already
  lists a council member gets none of these, so two sources of different dates never mix into one council.

Seventh leg (#5906): mayors on the U.S. Conference of Mayors' list -> int_uscm__mayor. id = 'uscm:' || md5. Only where no
  other source, the government's own website included, names a mayor, and only until the city's next mayoral election.

WHO IS CURRENT (#5943): an official whose term is over is not current. Open States often keeps an old end date for a mayor
who was re-elected, so its mayor stays current when the U.S. Conference of Mayors or the city's own website still names a
mayor with that last name. On 2026-12-31, 145 of these mayors could be checked and only 66 were still in office, so an
ended term nobody confirms is never shown as current. CivicPatch sometimes lists two people as the mayor elected on the
same day: then neither is current.

KEYS: PK id (text, = ocd_membership_id). No FK is declared: the official's
organization is identified by an OCD jurisdiction slug
(ocd-jurisdiction/.../place:tuscaloosa/government), which has no clean key into
public.jurisdictions (PK = census slug+geoid) — there is no OCD-slug -> census
crosswalk in the warehouse. The jurisdiction NAME is denormalized onto the row
(jurisdiction column) for display; resolving a hard FK is a follow-up.

The trigram (pg_trgm) GIN indexes on full_name and title back the API's ILIKE
name/title search.
*/

-- OpenStates officials (legislators, mayors, council where present) normalized
-- to the contract columns. office = the chamber/org classification; phone is not
-- carried by the OpenStates source.
with named_mayor as (
    -- The mayors two other sources name today, to confirm an Open States mayor whose term looks over.
    select state_code, {{ city_match_key('jurisdiction_name') }} as name_key, {{ last_name_key('full_name') }} as last_name
    from {{ ref('int_uscm__mayor') }}
    union
    select state_code, {{ city_match_key('jurisdiction_name') }}, {{ last_name_key('full_name') }}
    from {{ ref('int_official_page__council') }}
    where office = 'government' and {{ is_mayor_title('title') }}
),

openstates as (
    select
        ocd_membership_id                                     as id,
        full_name,
        title,
        jurisdiction,
        state_code,
        state,
        party,
        district,
        chamber                                               as office,
        email,
        cast(null as text)                                    as phone,
        photo_url,
        is_current or (
            chamber = 'government' and {{ is_mayor_title('title') }}
            and exists (
                select 1 from named_mayor as n
                where n.state_code = o.state_code
                  and n.name_key = {{ city_match_key("regexp_replace(o.jurisdiction, '\\s+government$', '', 'gi')") }}
                  and n.last_name = {{ last_name_key('o.full_name') }}
            )
        )                                                     as is_current
    from {{ ref('stg_openstates__official') }} as o
    where {{ names_a_person('o.full_name') }}
),

-- Scraped municipal council members (ingestion.municipal.load_council_officials)
-- — fills the gap where OpenStates has a city's mayor but not its council. Same
-- contract columns; carries phone AND a scraped biography when present (e.g.
-- Northport's CivicPlus directory detail pages).
scraped as (
    select
        ocd_membership_id                                     as id,
        full_name,
        title,
        jurisdiction,
        state_code,
        state,
        party,
        district,
        office,
        email,
        phone,
        photo_url,
        biography,
        is_current
    from {{ ref('stg_scraped__official') }}
),

-- CivicPatch / CivicMirror Civic-Data (CC0) officeholders (#2480): county, municipal and school-board seats.
-- Same contract columns. district carries the seat label; email is only what the source holds (office email
-- where published, nothing inferred) and email_source_url is that record's source. The verification status
-- and "as of" date stay in stg_civicpatch__official.
civicpatch as (
    select
        'civicpatch:' || membership_id                        as id,
        full_name,
        role                                                  as title,
        jurisdiction_name                                     as jurisdiction,
        state_code,
        state,
        cast(null as text)                                    as party,
        seat                                                  as district,
        office,
        email,
        case when email is not null then source_url end       as email_source_url,
        phone,
        cast(null as text)                                    as photo_url,
        cast(null as text)                                    as biography,
        is_current and not (
            {{ is_mayor_title('role') }}
            and min({{ last_name_key('full_name') }}) filter (where is_current and {{ is_mayor_title('role') }}) over same_place
             <> max({{ last_name_key('full_name') }}) filter (where is_current and {{ is_mayor_title('role') }}) over same_place
        )                                                     as is_current,
        website_url
    from {{ ref('stg_civicpatch__official') }}
    window same_place as (partition by state_code, office, jurisdiction_name)
),

-- Texas Municipal League directory (#2520): city officials (mayor, council, manager, secretary, attorney...) with
-- the official city hall phone. id = 'tml:' || individual id (an individual profile belongs to one city); a person
-- with two titles is one row, the first title alphabetically. No email is published.
tml as (
    select distinct on (tml_individual_id)
        'tml:' || tml_individual_id                           as id,
        full_name,
        title,
        jurisdiction_name                                     as jurisdiction,
        state_code,
        state,
        cast(null as text)                                    as party,
        cast(null as text)                                    as district,
        office,
        cast(null as text)                                    as email,
        cast(null as text)                                    as email_source_url,
        phone,
        cast(null as text)                                    as photo_url,
        cast(null as text)                                    as biography,
        is_current,
        website_url
    from {{ ref('stg_tml__official') }}
    where {{ names_a_person('full_name') }}
    order by tml_individual_id, title
),

-- Alabama Secretary of State city-county lookup (#2554): judges of probate, circuit clerks, absentee election managers
-- and sheriffs, with the office's phone. One row per person and office, so a circuit clerk who also runs absentee voting
-- has two. The website is the county's own, matched on its full name.
al_sos as (
    select
        'al_sos:' || o.office_id                              as id,
        o.full_name,
        o.office_title                                        as title,
        o.jurisdiction_name                                   as jurisdiction,
        o.state_code,
        o.state,
        cast(null as text)                                    as party,
        cast(null as text)                                    as district,
        o.office,
        cast(null as text)                                    as email,
        cast(null as text)                                    as email_source_url,
        o.phone,
        cast(null as text)                                    as photo_url,
        cast(null as text)                                    as biography,
        o.is_current,
        (
            select min(j.website_url)
            from {{ ref('jurisdictions') }} as j
            where j.state_code = o.state_code
              and j.jurisdiction_type = 'county'
              and lower(j.name) = lower(o.jurisdiction_name)
        )                                                     as website_url
    from {{ ref('stg_al_sos__office') }} as o
),

-- OpenStates carries no biography; only the scraped path does. Pad the OpenStates
-- side with a NULL biography so the union is column-compatible.
published_raw as (
    select id, full_name, title, jurisdiction, state_code, state,
           party, district, office, email, phone, photo_url,
           cast(null as text) as biography, is_current, cast(null as text) as email_source_url, cast(null as text) as source_website_url
    from openstates
    union all
    select id, full_name, title, jurisdiction, state_code, state,
           party, district, office, email, phone, photo_url, biography, is_current, cast(null as text) as email_source_url, cast(null as text) as source_website_url
    from scraped
    union all
    select id, full_name, title, jurisdiction, state_code, state,
           party, district, office, email, phone, photo_url, biography, is_current, email_source_url, website_url as source_website_url
    from civicpatch
    union all
    select id, full_name, title, jurisdiction, state_code, state,
           party, district, office, email, phone, photo_url, biography, is_current, email_source_url, website_url as source_website_url
    from tml
    union all
    select id, full_name, title, jurisdiction, state_code, state,
           party, district, office, email, phone, photo_url, biography, is_current, email_source_url, website_url as source_website_url
    from al_sos
),

-- Who the other sources already name for each city, town and county, under the same normalized name as the websites'.
published_place as materialized (
    select
        state_code,
        case when office = 'county' then 'county' else 'government' end as office,
        {{ city_match_key("regexp_replace(jurisdiction, '\\s+government$', '', 'gi')") }} as name_key,
        lower(btrim(full_name)) as full_name_key,
        title ~* '(council|alder|commission|trustee|select(man|men|woman|person|board)|supervisor)' as is_council_seat,
        {{ is_mayor_title('title') }} as is_mayor
    from published_raw
    where office in ('government', 'executive', 'county')
      and is_current is not false
),

place_with_council as materialized (
    select distinct state_code, office, name_key
    from published_place
    where is_council_seat and name_key is not null
),

official_page as (
    select
        c.official_page_id                                    as id,
        c.full_name,
        c.title,
        c.jurisdiction_name                                   as jurisdiction,
        c.state_code,
        c.state,
        cast(null as text)                                    as party,
        cast(null as text)                                    as district,
        c.office,
        c.email,
        case when c.email is not null then c.source_url end   as email_source_url,
        cast(null as text)                                    as phone,
        cast(null as text)                                    as photo_url,
        cast(null as text)                                    as biography,
        true                                                  as is_current,
        c.website_url,
        {{ city_match_key('c.jurisdiction_name') }} as name_key
    from {{ ref('int_official_page__council') }} as c
),

-- Mayors on the U.S. Conference of Mayors' list (#5906), for the places nobody else names a mayor for.
uscm as (
    select
        m.*,
        {{ city_match_key('m.jurisdiction_name') }} as name_key
    from {{ ref('int_uscm__mayor') }} as m
),

unioned_raw as (
    select * from published_raw
    union all
    select u.uscm_mayor_id as id, u.full_name, u.title, u.jurisdiction_name as jurisdiction, u.state_code, u.state,
           cast(null as text) as party, cast(null as text) as district, 'government' as office, cast(null as text) as email,
           cast(null as text) as phone, cast(null as text) as photo_url, cast(null as text) as biography, true as is_current,
           cast(null as text) as email_source_url, u.website_url as source_website_url
    from uscm as u
    where not exists (
        select 1 from published_place as h
        where h.state_code = u.state_code and h.office = 'government' and h.name_key = u.name_key and h.is_mayor
    )
      and not exists (
        select 1 from official_page as h
        where h.state_code = u.state_code and h.office = 'government' and h.name_key = u.name_key and {{ is_mayor_title('h.title') }}
    )
      and not exists (
        select 1 from published_place as h
        where h.state_code = u.state_code and h.office = 'government' and h.name_key = u.name_key
          and h.full_name_key = lower(btrim(u.full_name))
    )
    union all
    select p.id, p.full_name, p.title, p.jurisdiction, p.state_code, p.state,
           p.party, p.district, p.office, p.email, p.phone, p.photo_url, p.biography, p.is_current, p.email_source_url,
           p.website_url as source_website_url
    from official_page as p
    where (
        not exists (
            select 1 from place_with_council as h
            where h.state_code = p.state_code and h.office = p.office and h.name_key = p.name_key
        )
        -- The mayor is one seat, so it fills its own gap where another source lists the council but no mayor (#5906).
        or ({{ is_mayor_title('p.title') }} and not exists (
            select 1 from published_place as h
            where h.state_code = p.state_code and h.office = p.office and h.name_key = p.name_key and h.is_mayor
        ))
    )
      and not exists (
        select 1 from published_place as h
        where h.state_code = p.state_code and h.office = p.office and h.name_key = p.name_key
          and h.full_name_key = lower(btrim(p.full_name))
    )
),

-- Curated/scraped overrides for officials whose source carries no image or bio
-- (e.g. mayors — their photo + biography are on a city department / "meet the
-- <office>" page, not in OpenStates). Matched on name + state and coalesced, so
-- it patches the existing row without adding one. See seed official_photo_override.
photo_override as (
    select
        lower(trim(full_name)) as full_name_key,
        state_code,
        photo_url,
        nullif(trim(biography), '') as biography
    from {{ ref('official_photo_override') }}
),

-- Public contact emails copied from the official's own government page, and office corrections (#1062). Matched on
-- name + state + jurisdiction so a same-named official elsewhere in the state isn't touched.
contact_override as (
    select
        lower(trim(full_name)) as full_name_key,
        state_code,
        lower(trim(jurisdiction)) as jurisdiction_key,
        nullif(trim(email), '') as email,
        is_current,
        source_url
    from {{ ref('official_contact_override') }}
),

unioned as (
    select
        u.id, u.full_name, u.title, u.jurisdiction, u.state_code, u.state,
        u.party, u.district, u.office,
        coalesce(co.email, u.email)                           as email,
        case when co.email is not null then co.source_url
             else u.email_source_url
             end                                              as email_source_url,
        u.phone,
        u.source_website_url,
        coalesce(u.photo_url, po.photo_url)                   as photo_url,
        coalesce(u.biography, po.biography)                   as biography,
        coalesce(co.is_current, u.is_current)                 as is_current
    from unioned_raw u
    left join photo_override po
        on po.full_name_key = lower(trim(u.full_name))
       and po.state_code = u.state_code
    left join contact_override co
        on co.full_name_key = lower(trim(u.full_name))
       and co.state_code = u.state_code
       and co.jurisdiction_key = lower(trim(u.jurisdiction))
),

-- One website per state and normalized place name, for the lookup at the end. Each name is normalized once here. The
-- lookup used to do it again for every official and every place in the state, and ran for more than 24 minutes (#2554).
named_place as materialized (
    select
        j.state_code,
        j.name,
        j.jurisdiction_type,
        j.website_url,
        {{ city_match_key('j.name') }} as name_key
    from {{ ref('jurisdictions') }} as j
    where j.website_url is not null
),

place_website as materialized (
    select distinct on (state_code, name_key)
        state_code,
        name_key,
        website_url
    from named_place
    where name_key is not null
    order by
        state_code,
        name_key,
        -- A school district often has the town's exact name, so its type counts too, not only the end of its name.
        case when jurisdiction_type = 'school_district'
               or name ~* '(county|parish|school district| ccd)$' then 2 else 1 end,
        length(name),
        website_url
),

-- The place an official serves, only for local offices (government or executive). Null for everyone else.
official_place as materialized (
    select
        u.*,
        case when u.office in ('government', 'executive')
             then {{ city_match_key("regexp_replace(u.jurisdiction, '\\s+government$', '', 'gi')") }}
             end as place_key
    from unioned as u
)

-- Resolve the jurisdiction's official website for LOCAL leaders only
-- (office in government/executive — these carry a place name like
-- "Tuscaloosa Government"; legislators' "jurisdiction" is a committee, not a
-- place). No hard FK exists (see header), so we match on state_code + the
-- normalized place name: strip the trailing " Government" suffix, then run both
-- sides through normalize_jurisdiction_label_for_match (handles City of/county/
-- St.-> Saint, etc.). Multiple jurisdictions can normalize alike (city vs county
-- vs school district), so we prefer the municipality/place and the shortest name (place_website),
-- and require a non-null website. NULL for everyone who doesn't resolve.
select
    u.id, u.full_name, u.title, u.jurisdiction, u.state_code, u.state,
    u.party, u.district, u.office, u.email, u.email_source_url, u.phone, u.photo_url, u.biography, u.is_current,
    coalesce(jw.website_url, u.source_website_url) as website_url
from official_place u
left join place_website jw
    on jw.state_code = u.state_code
   and jw.name_key = u.place_key
