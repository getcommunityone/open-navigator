{{
  config(
    materialized='incremental',
    indexes=[
      {'columns': ["opp_status"], 'type': 'btree'},
      {'columns': ["close_date"], 'type': 'btree'},
      {'columns': ["agency_code"], 'type': 'btree'}
    ],
    unique_key='opportunity_id',
    incremental_strategy='delete+insert',
    on_schema_change='append_new_columns',
    pre_hook="alter table if exists {{ this }} add column if not exists eligibility_codes text[], add column if not exists funding_category_codes text[], add column if not exists fetched_at timestamptz",
    post_hook="update {{ this }} set is_open = false where is_open and opportunity_id not in (select cast(opportunity_id as text) from {{ ref('stg_grants_gov__opportunity') }} where is_open)"
  )
}}
{#- #2834: the new columns are added in place by the pre_hook (dbt-postgres can't append array columns: it emits a bare
    ARRAY type). Every run re-inserts all rows (no is_incremental filter), so they fill without a full refresh. The post_hook marks
    rows from earlier loads that this load didn't return as open as closed (kept, never deleted). -#}

/*
    Mart: public.grant_opportunity — one row per Grants.gov federal funding
    OPPORTUNITY (prospective grants open / forecasted for application). Sourced
    from stg_grants_gov__opportunity.

    DISTINCT ENTITY from public.grant (the 990 Schedule I mart): `grant` is
    historical nonprofit grantmaking ("who got funded"); `grant_opportunity` is
    open federal funding ("what's available now"). They are surfaced as separate
    /search result types ('grant' vs 'opportunity') and must not be conflated.

    Keying: opportunity_id is the natural PK (the Grants.gov opportunity id). No
    foreign keys — an opportunity has no resolved org/jurisdiction relationship
    yet (a future enrichment could bridge agency_code -> a gov org master).

    external_url is the canonical public Grants.gov detail page, so /search can
    link straight out without an internal detail route.
*/

with

opportunities as (
    select * from {{ ref('stg_grants_gov__opportunity') }}
)

select
    cast(opportunity_id as text)        as opportunity_id,
    cast(opportunity_number as text)    as opportunity_number,
    cast(title as text)                 as title,
    cast(agency_code as text)           as agency_code,
    cast(agency_name as text)           as agency_name,
    open_date,
    close_date,
    cast(opp_status as text)            as opp_status,
    cast(doc_type as text)              as doc_type,
    cast(aln as text)                   as aln,
    is_open,
    eligibility_codes,
    funding_category_codes,
    fetched_at,
    'https://www.grants.gov/search-results-detail/' || opportunity_id
                                        as external_url,
    current_timestamp                   as dbt_loaded_at
from opportunities
