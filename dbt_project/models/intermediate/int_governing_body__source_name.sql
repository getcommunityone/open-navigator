{{ config(
    materialized='table',
    tags=['intermediate', 'bodies'],
    indexes=[{'columns': ['jurisdiction_id', 'body_key'], 'unique': True}]
) }}

/*
    int_governing_body__source_name (#2536): the name a named source gives a place's main governing body.
    Grain: one row per jurisdiction x body_key (governing_body, or school_board for a school district).

    Source: CivicPatch organizations (CC0, #2480), such as "Louise Board of Aldermen" or "Mathis ISD Board of Trustees".
    The place's own name is taken off the front and what is left must be, in full, the name of a main governing body:
    "Library Trustee", "Tax Collector" and "Board of Health Member" are not.
    Matching: same state and kind, same name with the legal words and punctuation removed, and only when exactly one of
    our places has that name. Two Northside districts in Texas match neither.
*/

with org as (
    select
        organization_id,
        upper(state_code) as state_code,
        tier,
        regexp_replace(jurisdiction_name, '^(City|Town|Village|County|Borough|Township) of ', '', 'i') as place,
        organization_name
    from {{ source('bronze', 'bronze_officials_civicpatch_organization') }}
    where tier in ('county', 'municipal', 'school')
),

stripped as (
    select
        *,
        btrim(regexp_replace(regexp_replace(
            case when lower(left(organization_name, length(place) + 1)) = lower(place) || ' '
                 then substr(organization_name, length(place) + 2)
                 else organization_name end,
            '^(County|Parish) ', '', 'i'), ' Member$', '', 'i')) as body_name
    from org
),

named as (
    select
        organization_id,
        state_code,
        case tier when 'county' then 'county' when 'municipal' then 'place' else 'school_district' end as kind,
        case when tier = 'county' and body_name ~* '^(council|commission|board|legislature)$'
             then 'County ' || initcap(body_name) else body_name end as body_name,
        regexp_replace(regexp_replace(lower(place),
            ' *\m(county|parish|c?isd|consolidated independent school district|independent school district|school district|public schools|county schools|schools)$', ''),
            '[^a-z0-9]', '', 'g') as name_key
    from stripped
    where (tier = 'county' and body_name ~* '^(board of (county )?(commissioners|supervisors)|commissioners court|fiscal court|quorum court|police jury|council|commission|legislature|board)$')
       or (tier = 'municipal' and body_name ~* '^((city|town|village|common|borough) council|board of (aldermen|commissioners|selectmen)|select ?board|town board|village board|(city|town) commission)$')
       or (tier = 'school' and body_name ~* '^(school board|school committee|board of (education|trustees|directors|school directors))$')
),

place as (
    select
        jurisdiction_id,
        state_code,
        case when jurisdiction_type in ('city', 'town') then 'place' else jurisdiction_type end as kind,
        regexp_replace(regexp_replace(lower(name),
            ' *\m(county|parish|consolidated independent school district|independent school district|school district|public schools|county schools|schools)$', ''),
            '[^a-z0-9]', '', 'g') as name_key
    from {{ ref('jurisdictions') }}
    where (jurisdiction_type in ('city', 'town', 'county') and is_government)
       or (jurisdiction_type = 'school_district' and funcstat is distinct from 'F')
),

only_place as (
    select kind, state_code, name_key, min(jurisdiction_id) as jurisdiction_id
    from place
    where name_key <> ''
    group by kind, state_code, name_key
    having count(*) = 1
)

select distinct on (p.jurisdiction_id)
    p.jurisdiction_id::text                                                           as jurisdiction_id,
    case when p.kind = 'school_district' then 'school_board' else 'governing_body' end as body_key,
    n.body_name::text                                                                 as body_name,
    'civicpatch'::text                                                                as source
from named as n
join only_place as p on p.kind = n.kind and p.state_code = n.state_code and p.name_key = n.name_key
group by p.jurisdiction_id, p.kind, n.body_name
order by p.jurisdiction_id, count(*) desc, n.body_name
