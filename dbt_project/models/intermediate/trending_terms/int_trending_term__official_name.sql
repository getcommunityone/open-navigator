{{ config(
    post_hook=["analyze {{ this }}"],materialized='table', tags=['intermediate', 'trending_terms'],
          indexes=[{'columns': ['name_key', 'state_code'], 'unique': true}]) }}

/*
    Public officials' names as "first last" per state (#1399, #1469): one row per lower-case first+last name and
    2-letter state_code of an elected official (person_government) or state legislator (legislator). A candidate term
    shaped like a person's name may surface as public_official only when the official's state_code matches a state
    where the term is said (or is on the reviewed public-figure seed). Gold only.
*/

with names as (
    select lower(btrim(full_name)) as full_name, upper(btrim(state_code)) as state_code
    from {{ ref('person_government') }}
    where full_name is not null and nullif(btrim(state_code), '') is not null
    union
    select lower(btrim(full_name)) as full_name, upper(btrim(state_code)) as state_code
    from {{ ref('legislator') }}
    where full_name is not null and nullif(btrim(state_code), '') is not null
),

parts as (
    select
        regexp_split_to_array(regexp_replace(full_name, '[^a-z'' -]', '', 'g'), '[ -]+') as a,
        state_code
    from names
)

select distinct
    (a[1] || ' ' || a[array_length(a, 1)])::text as name_key,
    state_code::text                             as state_code
from parts
where array_length(a, 1) >= 2 and a[1] ~ '^[a-z]{2,}$' and a[array_length(a, 1)] ~ '^[a-z'']{2,}$'
