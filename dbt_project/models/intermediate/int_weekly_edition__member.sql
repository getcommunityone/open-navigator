{{
    config(
        materialized='table',
        tags=['intermediate', 'editions'],
        indexes=[
            {'columns': ['edition_jurisdiction_id', 'member_jurisdiction_id'], 'unique': True},
            {'columns': ['member_jurisdiction_id']},
        ]
    )
}}

/*
    int_weekly_edition__member: whose lines go into whose edition (#3511).

    GRAIN: one row per (edition_jurisdiction_id, member_jurisdiction_id). PK: both.
    - A city, town or township, or school district edition holds only its own lines (a row for itself). It is never
      folded into its county (owner, 2026-12-13).
    - A county's edition is its roll-up: a row for itself and one for every place place_county links to it, so a
      place in two counties is a member of both.
*/

select jurisdiction_id::text as edition_jurisdiction_id, jurisdiction_id::text as member_jurisdiction_id
from {{ ref('jurisdictions') }}
where jurisdiction_type in ('city', 'town', 'school_district', 'county')

union all

select county_jurisdiction_id::text, jurisdiction_id::text
from {{ ref('place_county') }}
