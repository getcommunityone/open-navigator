{{ config(
    materialized='table',
    indexes=[{'columns': ['legislative_district_id'], 'type': 'btree'}]
) }}

/*
    public.legislative_district_member — who holds each state senate and state house seat today (#4404).
    Grain: one row per district and current legislator (a district can elect several: New Hampshire, Arizona, Idaho).

    A current seat in body_membership (Open States, the state's senate or house) is matched to its Census district by
    the district's name, compared without case, punctuation, the words 'and', 'district' and 'ward', or leading zeros:
    Open States 'Merrimack 8' is Census 'Merrimack 08', 'Norfolk, Worcester and Middlesex' is
    'Norfolk-Worcester-Middlesex'. Idaho elects two members per district by seat ('10A', '10B'); when the name doesn't
    match as written, the trailing seat letter is dropped. A seat no Census district matches (New Hampshire's
    floterial districts, at-large seats) is left out, never guessed. Congress members aren't held yet: a congressional
    district has no row here.

    PK : (legislative_district_id, legislator_person_uid)
    FK : legislative_district_id -> legislative_district ; legislator_person_uid -> legislator
*/

with seat as (
    select
        m.legislator_person_uid,
        m.person_id,
        m.member_name,
        m.role_title,
        g.state_code,
        case when g.body_name ~* '(senate|legislature)' then 'sldu' else 'sldl' end      as layer,
        {{ legislative_district_key('m.district') }}                                     as district_key
    from {{ ref('body_membership') }} as m
    join {{ ref('governing_body') }} as g on g.governing_body_id = m.governing_body_id
    where m.is_current
      and m.legislator_person_uid is not null
      and g.body_type = 'legislature_chamber'
      and nullif(btrim(m.district), '') is not null
),

district as (
    select
        legislative_district_id, layer, state_code,
        {{ legislative_district_key('district_name') }}                                  as district_key
    from {{ ref('legislative_district') }}
    where layer in ('sldu', 'sldl')
),

matched as (
    select distinct on (s.layer, s.state_code, s.legislator_person_uid)
        d.legislative_district_id, s.legislator_person_uid, s.person_id, s.member_name, s.role_title, s.state_code
    from seat as s
    join district as d
      on d.layer = s.layer and d.state_code = s.state_code
     and (d.district_key = s.district_key
          or d.district_key = regexp_replace(s.district_key, '^(\d+)[ab]$', '\1'))
    -- An exact name match wins over the seat-letter fallback.
    order by s.layer, s.state_code, s.legislator_person_uid, (d.district_key = s.district_key) desc
)

select
    m.legislative_district_id::text                                     as legislative_district_id,
    m.legislator_person_uid::text                                       as legislator_person_uid,
    m.person_id::text                                                   as person_id,
    m.member_name::text                                                 as member_name,
    m.role_title::text                                                  as role_title,
    m.state_code::text                                                  as state_code
from matched as m
join {{ ref('legislator') }} as l on l.person_uid = m.legislator_person_uid
