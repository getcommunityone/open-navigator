{{
  config(
    materialized='table',
    on_schema_change='fail',
    contract={'enforced': true},
    tags=['marts', 'person', 'officials', 'api'],
    unique_key='person_id',
    indexes=[
      {'columns': ['person_id'], 'unique': True},
      {'columns': ['master_person_id'], 'type': 'btree'},
      {'columns': ['jurisdiction_id'], 'type': 'btree'},
      {'columns': ['state_code'], 'type': 'btree'},
      {'columns': ['is_current'], 'type': 'btree'},
      {'columns': ["full_name gin_trgm_ops"], 'type': 'gin'}
    ]
  )
}}

/*
public.person_government — government officials as a PERSON SUBTYPE.

A "subclass" of person: an elected/appointed official is a kind of person, so it
is modelled here as a first-class member of the person family rather than as an
orphan officials table. Unlike mdm_person (the probabilistically-resolved master
for nonprofit officers / legislators), a government official already has an
EXACT, stable identity — its OCD membership id — so it gets a DETERMINISTIC
person identity (person_id = the OCD membership id). No Splink matching is run,
which is deliberate: it avoids both the heavy person-resolution rebuild and the
over-fragmentation that probabilistic matching produces for these single-name
roster rows.

Why a subtype and not "just use mdm_person": mdm_person carries no photo, office
title, jurisdiction, or biography — the attributes that define an official — and
these officials are not loaded into the deployed mdm_person at all. This subtype
carries those government-specific columns natively.

GRAIN: one row per official×role (= one government-person occurrence), keyed by
person_id. Sourced 1:1 from contact_official (the officials role mart), which
already unions OpenStates + scraped council members, applies the photo/bio
override seed, and resolves the jurisdiction website. We re-project that here with
the person-identity framing rather than re-deriving it, so contact_official stays
the single officials mart and nothing downstream of it changes.

KEYS:
  - PK person_id (text, = OCD membership id).
  - FK jurisdiction_id -> public.jurisdictions (nullable). Local officials only (#4479): matched by state,
    kind of government (municipal, county or school district) and normalized name, among places that are
    governments. When several fit, the one with the exact name wins; in Vermont, where a town and the village or
    city inside it share a name and are separate governments, "Town of" or "City of" / "Village of" decides; where a
    city and a township share a name and townships have no mayor, a mayor is the city's.
    Anything still unclear stays NULL: a name is never guessed.
  - jurisdiction_match_method says how a local official was linked, or why not (unmatched_*). NULL for state
    offices and legislature committees, which have no local government to link to.
  - master_person_id (text, nullable): reserved for a future DETERMINISTIC link
    to mdm_person.master_person_id (e.g. a mayor who is also a known 990 officer).
    Always NULL today; no FK is enforced because the relationship is unpopulated
    and we will not couple this lightweight subtype to the heavy person master
    until a deterministic crosswalk exists.

The pg_trgm GIN index on full_name backs ILIKE name search; the API person-detail
endpoint looks officials up by person_id (PK).
*/

with official_name as (
    -- "Lincoln Government" -> "Lincoln", and the short forms sources use, spelled the way jurisdictions spells them.
    select
        o.id,
        o.state_code,
        o.office,
        o.title,
        o.jurisdiction,
        regexp_replace(regexp_replace(regexp_replace(regexp_replace(
            regexp_replace(o.jurisdiction, '\s+government$', '', 'i'),
            '\mst\s', 'St. ', 'gi'),
            '\mmt\.?\s', 'Mount ', 'gi'),
            '\sCISD$', ' Consolidated Independent School District'),
            '\sISD$', ' Independent School District') as place_name
    from {{ ref('contact_official') }} as o
    where o.office in ('government', 'county', 'school_board')
),

official_place as materialized (
    select
        o.id,
        o.state_code,
        case when o.office = 'county' or (o.office = 'government' and o.place_name ~* '\scounty$') then 'county'
             when o.office = 'school_board' then 'school_district'
             else 'municipal' end as place_kind,
        {{ normalize_jurisdiction_label_for_match('o.place_name') }} as name_key,
        lower(btrim(regexp_replace(o.place_name, '^(city|town|village|borough|township) of\s+', '', 'i'))) as exact_name,
        case
            -- Only Vermont: elsewhere our city / town split is not the state's own legal class.
            when o.state_code = 'VT' and o.jurisdiction ~* '^town of ' then 'town'
            when o.state_code = 'VT' and o.jurisdiction ~* '^(city|village) of ' then 'city'
            -- In these states a township (our "town") is run by a supervisor, trustees or commissioners, never a mayor.
            when o.state_code in ('IL', 'KS', 'MI', 'MN', 'ND', 'NE', 'NY', 'OH', 'PA', 'WI')
                 and o.title ~* '^mayor\M' then 'city'
        end as named_type
    from official_name as o
),

-- Each place name is normalized once, then hash joined; a per-official lookup took minutes (#2554).
place as materialized (
    select
        j.jurisdiction_id,
        j.state_code,
        j.jurisdiction_type,
        case when j.jurisdiction_type in ('city', 'town') then 'municipal' else j.jurisdiction_type end as place_kind,
        {{ normalize_jurisdiction_label_for_match('j.name') }} as name_key,
        lower(btrim(j.name)) as exact_name
    from {{ ref('jurisdictions') }} as j
    where j.is_government
      and j.jurisdiction_type in ('city', 'town', 'county', 'school_district')
),

candidate as (
    select
        o.id,
        p.jurisdiction_id,
        p.exact_name = o.exact_name as is_exact,
        p.exact_name = o.exact_name and p.jurisdiction_type = o.named_type as is_exact_and_type
    from official_place as o
    join place as p
      on p.state_code = o.state_code
     and p.place_kind = o.place_kind
     and p.name_key = o.name_key
),

counted as (
    select
        id,
        count(*) as n,
        count(*) filter (where is_exact) as n_exact,
        count(*) filter (where is_exact_and_type) as n_typed,
        min(jurisdiction_id) as only_id,
        min(jurisdiction_id) filter (where is_exact) as exact_id,
        min(jurisdiction_id) filter (where is_exact_and_type) as typed_id
    from candidate
    group by id
),

linked as (
    select
        o.id,
        case when c.n = 1 then c.only_id
             when c.n_exact = 1 then c.exact_id
             when c.n_typed = 1 then c.typed_id
             end as jurisdiction_id,
        case when c.n = 1 then 'state_and_name'
             when c.n_exact = 1 then 'state_and_exact_name'
             when c.n_typed = 1 then 'state_name_and_place_type'
             when c.n > 1 then 'unmatched_several_places'
             else 'unmatched_no_such_place'
             end as match_method
    from official_place as o
    left join counted as c on c.id = o.id
)

select
    o.id                                                  as person_id,
    cast(null as text)                                    as master_person_id,
    o.full_name,
    o.title,
    o.jurisdiction,
    l.jurisdiction_id,
    o.office,
    o.state_code,
    o.state,
    o.party,
    o.district,
    o.email,
    o.email_source_url,
    -- sha256 of the normalized official email (#1062). Survives into the public
    -- serving copy (the email itself does not), so the API can verify a profile
    -- claim by comparing the signed-in user's hashed email without ever seeing
    -- the official's address.
    case
        when nullif(btrim(o.email), '') is null then cast(null as text)
        else encode(sha256(convert_to(lower(btrim(o.email)), 'UTF8')), 'hex')
    end                                                   as email_sha256,
    o.phone,
    o.photo_url,
    o.biography,
    o.website_url,
    o.is_current,
    l.match_method::text                                  as jurisdiction_match_method,
    case l.match_method
        when 'state_and_name' then 0.95
        when 'state_and_exact_name' then 0.90
        when 'state_name_and_place_type' then 0.90
    end::numeric(3, 2)                                    as jurisdiction_match_confidence
from {{ ref('contact_official') }} o
left join linked as l on l.id = o.id
