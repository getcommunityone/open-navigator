-- Regression test (#1066): state legislature committee memberships in person_government
-- must not carry a bare county/parish name as their jurisdiction (which reads as a
-- county government official, e.g. Alabama's "Tuscaloosa County" delegation committee).
select
    person_id,
    full_name,
    title,
    jurisdiction,
    office,
    state_code
from {{ ref('person_government') }}
where office = 'committee'
  and trim(coalesce(jurisdiction, '')) ~* '(?:county|parish)$'
