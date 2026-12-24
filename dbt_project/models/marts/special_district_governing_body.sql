{{ config(
    materialized='table',
    on_schema_change='fail',
    contract={'enforced': true},
    tags=['marts', 'bodies', 'special_districts'],
    indexes=[
      {'columns': ['governing_body_id'], 'unique': True},
      {'columns': ['jurisdiction_id'], 'unique': True},
      {'columns': ['state_code'], 'type': 'btree'}
    ]
) }}

/*
    special_district_governing_body (#2877): the board of each special district we track (#2874).

    Grain: one row per district with special_districts.is_tracked. Columns and governing_body_id follow governing_body,
    so the rows can move there once districts join jurisdictions (#2880); until then governing_body's foreign key to
    jurisdictions can't hold them.

    body_name is the usual name for the state and kind of district (seed special_district_board_names, from the Census
    Bureau's Individual State Descriptions: 2022), else the neutral "Governing Board". Neither is confirmed for the
    district, so name_source is always 'default': never show it as observed.
*/

with district as (
    select jurisdiction_id, name, state_code, state_name, district_function_code
    from {{ ref('special_districts') }}
    where is_tracked
),

-- A district can match two rows of its state (a fire and water name): the longer pattern is the more specific one.
usual_name as (
    select distinct on (d.jurisdiction_id)
        d.jurisdiction_id,
        n.body_name,
        n.name_basis
    from district as d
    join {{ ref('special_district_board_names') }} as n
        on n.state_code = d.state_code
       and d.district_function_code = any(string_to_array(n.function_codes, '|'))
       and d.name ~* n.name_pattern
    order by d.jurisdiction_id, length(n.name_pattern) desc, n.name_pattern
)

select
    md5(d.jurisdiction_id || '|governing_body')::text   as governing_body_id,
    d.jurisdiction_id::varchar                          as jurisdiction_id,
    d.state_code::text                                  as state_code,
    d.state_name::text                                  as state,
    'governing_body'::text                              as body_key,
    coalesce(u.body_name, 'Governing Board')::text      as body_name,
    'board'::text                                       as body_type,
    'special_district'::text                            as body_group,
    (case
        when d.district_function_code in ('80', '91', '98') then 'water_sewer'
        when d.district_function_code in ('24', '96') then 'fire'
        when d.district_function_code in ('01', '87', '94') then 'transit'
        when d.district_function_code = '61' then 'parks'
        else 'board'
    end)::text                                          as body_subtype,
    true                                                as is_primary,
    'default'::text                                     as name_source,
    coalesce(u.name_basis, 'generic')::text             as name_basis
from district as d
left join usual_name as u on u.jurisdiction_id = d.jurisdiction_id
