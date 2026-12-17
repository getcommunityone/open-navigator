{{ config(materialized='table') }}

/*
    public.facility_care_link (#2897, phase 1): the ways a facility publishes to check an ER's wait, an urgent care's
    line or a clinic's open appointments, from the hand-checked seed facility_care_link_seed. Read by
    GET /api/help/care-links and the help agent's get_service.

    GRAIN: one row per facility and link_kind. A facility is its ccn when it has one, else its name in its jurisdiction.

    Served only when:
      * the link was checked by hand in the last 180 days (the API applies the rule again, so a row that ages out
        between builds is never served), and
      * a third_party link's terms were read and allow linking (third_party_terms_allow_link is true).
    A row whose jurisdiction isn't in jurisdictions is left out, so the foreign key holds.

    PK : facility_care_link_id = md5(facility key|link_kind)
    FK : jurisdiction_id -> jurisdictions
         ccn will reference the hospital mart (#2623) once it exists, as hospital_ed_time's ccn will.
*/

with seed as (
    select
        nullif(trim(s.ccn), '')            as ccn,
        trim(s.facility_name)              as facility_name,
        trim(s.jurisdiction_id)            as jurisdiction_id,
        trim(s.link_kind)                  as link_kind,
        trim(s.url_or_phone)               as url_or_phone,
        trim(s.publisher)                  as publisher,
        s.checked_on,
        s.third_party_terms_allow_link,
        nullif(trim(s.notes), '')          as notes
    from {{ ref('facility_care_link_seed') }} as s
)

select
    md5(
        coalesce(s.ccn, s.facility_name || '|' || s.jurisdiction_id) || '|' || s.link_kind
    )::text                                as facility_care_link_id,
    s.ccn::text                            as ccn,
    s.facility_name::text                  as facility_name,
    s.jurisdiction_id::text                as jurisdiction_id,
    j.state_code::text                     as state_code,
    j.state_name::text                     as state,
    s.link_kind::text                      as link_kind,
    s.url_or_phone::text                   as url_or_phone,
    s.publisher::text                      as publisher,
    s.checked_on::date                     as checked_on,
    s.notes::text                          as notes
from seed as s
inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = s.jurisdiction_id
where s.checked_on >= current_date - 180
  and (s.publisher <> 'third_party' or s.third_party_terms_allow_link is true)
  and (s.link_kind = 'phone' or s.url_or_phone like 'https://%')
