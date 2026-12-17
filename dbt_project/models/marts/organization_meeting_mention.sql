{{ config(materialized='table', tags=['marts', 'organization', 'mdm']) }}

/*
    organization_meeting_mention (#1063): organizations named as applicants or petitioners in Tuscaloosa meetings,
    linked to mdm_organization. One row per meeting mention (event_person row) that names exactly one organization.

    PK  organization_meeting_mention_id = md5('org_meeting_mention|' || event_person_id || '|' || master_org_id)
    FK  master_org_id   -> mdm_organization.master_org_id
        event_person_id -> event_person.event_person_id (a relationships test: event_person is partitioned, so its
                           key is (event_person_id, extracted_at) and Postgres can't enforce a one-column FK into it)

    The match is deterministic, never fuzzy:
    - the record's role says applicant or petitioner;
    - the name as recorded (full_name, else appeared_as) reads as an organization (classify_name_entity_type), so an
      individual applicant is never matched or enriched and stays as the record names them;
    - normalize_org_name(name) equals mdm_organization.org_name_norm, in the same state and city;
    - exactly one organization matches. A name that matches two organizations is left out, not guessed.

    evidence keeps the name and role exactly as the record gives them.
*/

with mention as (
    select
        ep.event_person_id,
        ep.analysis_id,
        ep.role,
        ep.state_code,
        ep.jurisdiction_name,
        lower(trim(unaccent(ep.city)))                                         as city_norm,
        coalesce(nullif(btrim(ep.full_name), ''), nullif(btrim(ep.appeared_as), '')) as named_as
    from {{ ref('event_person') }} as ep
    where ep.state_code = 'AL'
      and lower(coalesce(ep.jurisdiction_name, '') || ' ' || coalesce(ep.city, '')) like '%tuscaloosa%'
      and lower(coalesce(ep.role, '')) ~ '\y(applicant|petitioner)s?\y'
),

org_named as (
    select
        m.*,
        {{ normalize_org_name('m.named_as') }} as name_norm
    from mention as m
    where m.named_as is not null
      and {{ classify_name_entity_type('m.named_as') }} = 'organization'
),

candidate as (
    select
        n.event_person_id,
        o.master_org_id,
        count(*) over (partition by n.event_person_id) as n_matches
    from org_named as n
    inner join {{ ref('mdm_organization') }} as o
        on o.org_name_norm = n.name_norm
       and o.state_code = n.state_code
       and o.city_norm = n.city_norm
    where n.name_norm is not null
),

meeting as (
    -- meeting_date and event_date are text in event_meeting; only an ISO date is read, anything else stays null.
    select
        event_meeting_id,
        case
            when coalesce(meeting_date, event_date) ~ '^\d{4}-\d{2}-\d{2}'
                then left(coalesce(meeting_date, event_date), 10)::date
        end as event_date
    from {{ ref('event_meeting') }}
)

select distinct on (n.event_person_id)
    md5('org_meeting_mention|' || n.event_person_id || '|' || c.master_org_id)::text as organization_meeting_mention_id,
    c.master_org_id::text                                                         as master_org_id,
    n.event_person_id::text                                                       as event_person_id,
    n.analysis_id::integer                                                         as event_meeting_id,
    lower(substring(lower(n.role) from '(applicant|petitioner)'))::text           as role,
    mt.event_date::date                                                           as event_date,
    n.jurisdiction_name::text                                                     as jurisdiction_name,
    n.state_code::varchar(2)                                                      as state_code,
    ({{ state_code_to_name('n.state_code') }})::text                              as state,
    ('"' || n.named_as || '", ' || n.role)::text                                  as evidence
from org_named as n
inner join candidate as c on c.event_person_id = n.event_person_id and c.n_matches = 1
left join meeting as mt on mt.event_meeting_id = n.analysis_id
order by n.event_person_id
