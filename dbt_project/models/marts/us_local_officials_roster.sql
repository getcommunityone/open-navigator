{{ config(materialized='table', tags=['marts', 'open_data']) }}

/* Open data: current members of local bodies, in their public role only (#5964). Grain: one row per body, member and
   role. A narrower copy of body_membership.

   A row needs a government page that names the member and the day we checked it. Left out: party, phone, photo and
   biography; an email that isn't on a government domain; and names from the Texas Municipal League and the U.S.
   Conference of Mayors, whose lists we have no license to republish. Student and youth members are left out too: they
   may be minors. */
with checked as (
    select person_id, max(verified_on) as verified_on
    from {{ ref('person_government_term') }}
    where verified_on is not null
    group by person_id
)

select
    m.body_membership_id::text  as body_membership_id,
    b.governing_body_id::text   as governing_body_id,
    b.jurisdiction_id::text     as jurisdiction_id,
    b.ocd_id::text              as ocd_id,
    b.geoid::text               as geoid,
    b.fips::text                as fips,
    b.state_code::text          as state_code,
    b.state::text               as state,
    b.body_type::text           as body_type,
    m.member_name::text         as member_name,
    m.role::text                as role,
    m.role_title::text          as role_title,
    m.district::text            as district,
    m.start_date::date          as start_date,
    m.end_date::date            as end_date,
    case when {{ is_government_domain('o.email') }} then o.email end::text as email,
    m.source_url::text          as official_source_url,
    c.verified_on::date         as as_of_date
from {{ ref('body_membership') }} as m
inner join {{ ref('us_local_governing_bodies') }} as b on b.governing_body_id = m.governing_body_id
inner join checked as c on c.person_id = m.person_id
left join {{ ref('contact_official') }} as o on o.id = m.person_id and o.is_current
where m.is_current
  and {{ is_government_domain('m.source_url') }}
  and m.person_id !~ '^(tml|uscm):'
  and concat_ws(' ', m.role, m.role_title) !~* '\m(student|youth|teen|junior)'
