{{ config(materialized='view') }}

/*
    Staging: local officeholders from CivicPatch / CivicMirror Civic-Data (CC0), #2480.

    Sources (landed by ingestion.civicpatch.civic_data):
      bronze.bronze_officials_civicpatch_membership  (one row per officeholding)
      bronze.bronze_officials_civicpatch_organization (body + jurisdiction name/division/website/tier)
      stg_civicpatch__person                          (name, office phone, profile URL, verification)

    GRAIN: one row per membership (membership_id). Only the three tiers the officials list serves are kept:
    county -> office 'county', municipal -> 'government', school -> 'school_board'. Memberships whose
    person file is missing are dropped (no name to show).

    is_current: no end date, or an end on/after today. Ends are partial ISO dates (YYYY, YYYY-MM,
    YYYY-MM-DD); they are compared as text at their own precision, so "2026" is still current in 2026.
    An end that is not an ISO date counts as current (unknown, not past).

    source_url: the membership's first source, else the person's. verification_status comes from the
    person record and rides along so the UI can say "as of <source_retrieved>".
*/

with m as (
    select * from {{ source('bronze', 'bronze_officials_civicpatch_membership') }}
    where tier in ('county', 'municipal', 'school')
),

o as (
    select * from {{ source('bronze', 'bronze_officials_civicpatch_organization') }}
)

select
    m.membership_id,
    m.person_id,
    m.organization_id,
    p.full_name,
    nullif(trim(m.role), '')                                       as role,
    nullif(trim(m.seat), '')                                       as seat,
    nullif(trim(m.how_seated), '')                                 as how_seated,
    nullif(trim(m.start_date), '')                                 as start_date,
    nullif(trim(m.end_date), '')                                   as end_date,
    m.tier,
    case m.tier when 'county' then 'county'
                when 'municipal' then 'government'
                when 'school' then 'school_board' end              as office,
    coalesce(o.jurisdiction_name, o.organization_name)             as jurisdiction_name,
    o.division_id,
    nullif(trim(o.jurisdiction_website), '')                       as website_url,
    upper(m.state_code)                                            as state_code,
    {{ state_code_to_name('upper(m.state_code)') }}                as state,
    p.phone,
    p.email,
    p.profile_url,
    coalesce(nullif(trim(m.sources -> 0 ->> 'url'), ''), p.source_url) as source_url,
    coalesce(nullif(trim(m.sources -> 0 ->> 'retrieved'), ''), p.source_retrieved) as source_retrieved,
    p.verification_status,
    (
        nullif(trim(m.end_date), '') is null
        or nullif(trim(m.end_date), '') !~ '^\d{4}(-\d{2}(-\d{2})?)?$'
        or trim(m.end_date) >= left(to_char(current_date, 'YYYY-MM-DD'), length(trim(m.end_date)))
    )                                                              as is_current
from m
join {{ ref('stg_civicpatch__person') }} p on p.person_id = m.person_id
left join o on o.organization_id = m.organization_id
where p.full_name is not null
