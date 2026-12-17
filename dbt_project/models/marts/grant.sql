{# Trigram GIN indexes (grant_*_trgm_idx) let grants search (search_grants_pg)
   serve an ILIKE '%term%' over the three free-text columns from an index instead
   of a full seq-scan of all ~6.7M rows. Without them the unified /search grants
   leg ran ~19s on an unfiltered query and (pre per-type timeout) sank the whole
   homepage past the frontend's 20s abort. Requires the pg_trgm extension, which
   the first post_hook ensures.
   maintenance_work_mem 1GB (SET LOCAL, so only this model's transaction): the seven index builds, three of them GIN
   trigram, run after the table is written and spill less than at the 64 MB server default (#3663). #}
{{
  config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='grant_id',
    on_schema_change='fail',
    pre_hook=[
      "{{ swap_guard() }}",
      "set local work_mem = '128MB'",
      "set local maintenance_work_mem = '1GB'"
    ],
    indexes=[
      {'columns': ["grantor_master_org_id"], 'type': 'btree'},
      {'columns': ["grantee_master_org_id"], 'type': 'btree'},
      {'columns': ["grantor_state_code"], 'type': 'btree'},
      {'columns': ["amount DESC NULLS LAST"], 'type': 'btree'},
      {'columns': ["grantor_name gin_trgm_ops"], 'type': 'gin'},
      {'columns': ["grantee_name gin_trgm_ops"], 'type': 'gin'},
      {'columns': ["purpose gin_trgm_ops"], 'type': 'gin'}
    ],
    post_hook=[
      "{{ swap_guard_check() }}",
      "{{ drop_removed_grants() }}"
    ]
  )
}}

/*
    Mart: public.grant — one row per grant line (grantor org -> grantee, cash
    amount, purpose), from two filings told apart by filing_form: '990' = Schedule
    I Part II of a public charity (stg_grants_gt990__schedule_i) and '990-PF' =
    Part XV grants paid by a private foundation (stg_grants_gt990pf__grants, three
    most recent tax years, #1074). The 990-PF lists no recipient EIN, so those
    rows carry the grantee by name/city/state only; the hash grain is unchanged
    (the source_url differs per filing, so the two forms cannot collide).

    Left out of this mart (owner decision, 2026-12-09, #1074): (1) 990-PF transfers from a charity to itself, where the
    grantor and grantee have the same core name (a trust paying its own foundation, e.g. GATES FOUNDATION TRUST ->
    GATES FOUNDATION); they stay in staging (is_same_charity_transfer) and bronze; (2) free medicine from patient
    assistance programs, tracked in patient_assistance_grant (seed patient_assistance_pattern).

    Grantor resolution: the filer EIN is joined to mdm_organization_nonprofit
    (the EIN-keyed MDM satellite) to pick up master_org_id, then to
    mdm_organization for the grantor's golden location (state_code, city_norm)
    so grants search can filter by grantor location WITHOUT a separate bridge.
    Every Schedule I filer is itself a 990-filing nonprofit, so the grantor
    almost always resolves; rows whose grantor EIN has no master record are
    dropped (grantor_master_org_id is a NOT-NULL FK).

    Grantee resolution: optional. When the grantee EIN is present AND matches an
    org master, grantee_master_org_id is filled; otherwise it is NULL (grantee
    is carried by name only). FK enforced for non-null values.

    grant_id is a deterministic surrogate hash over the FULL grant-line grain.
    The source (990 Schedule I Part II) has no stable per-line id, and a filing
    legitimately reports the same grantor/grantee/amount/purpose more than once
    while differing only in recipient location or IRC section. So the grain MUST
    include the recipient location/section columns, not just
    grantor/grantee/amount/purpose/url, otherwise distinct grant lines collide.
    Investigation (2026-06): of ~31k key collisions on the old narrow grain,
    ~1.7k differed by grantee_zip / grantee_city / grantee_state_code /
    irc_section / valuation_method / noncash_description (genuinely distinct
    lines, kept) while the rest were fully-identical rows (true duplicates: same
    filing ingested twice / re-reported). The `deduped` CTE drops only
    fully-identical rows (it dedupes on grant_id, the hash over EVERY grain
    column), so true dupes collapse to one row and location/section-differing
    lines survive. The hash is stable within a build given stable bronze content.

    INCREMENTAL (#4054): a full build rewrites ~10M rows and seven indexes, about 21 minutes, even when no grant changed.
    Every other column follows from grant_id, so a run writes only the grants that are missing here or whose organization
    match, state or city changed. It merges rather than deletes and inserts, because company_grant has a foreign key to
    grant_id. drop_removed_grants then deletes the grants that should no longer be here.
*/

with

-- grant_id, the full-grain dedupe, the same-charity flag and the patient-assistance rule all come from
-- int_grants__line (shared with patient_assistance_grant). This mart keeps what is left: real grants.
grants as (
    select *
    from {{ ref('int_grants__line') }}
    where not is_left_out_transfer
      and patient_assistance_rule_id is null
),

resolved as (
    -- PERF: join the base MDM tables DIRECTLY rather than through a shared
    -- `org_master_by_ein` CTE. The EIN->master satellite is referenced twice
    -- (grantor + grantee). When wrapped in a CTE, Postgres materializes it and
    -- loses the unique-EIN cardinality, which made the planner pick a merge
    -- join with a ~34-billion-row intermediate + sort/materialize (the old
    -- ~31-min build). Joining the base tables directly lets it use the existing
    -- indexes (mdm_organization_nonprofit_ein_idx, mdm_organization PK on
    -- master_org_id) and pick parallel hash joins instead. EIN is verified
    -- unique in mdm_organization_nonprofit, so no fan-out. No new index needed.
    select
        g.*,
        gm.master_org_id   as grantor_master_org_id,
        gl.state_code      as grantor_state_code,
        gl.city_norm       as grantor_city_norm,
        am.master_org_id   as grantee_master_org_id
    from grants g
    join {{ ref('mdm_organization_nonprofit') }} gm
        on gm.ein = g.grantor_ein
        and gm.ein is not null
    left join {{ ref('mdm_organization') }} gl
        on gl.master_org_id = gm.master_org_id
    left join {{ ref('mdm_organization_nonprofit') }} am
        on g.grantee_ein is not null
        and am.ein = g.grantee_ein
)

select
    -- grant_id is computed once, in int_grants__line (same surrogate key, same 15 columns); recomputing the md5 here
    -- over ~10M rows gave the identical value (#3663).
    grant_id,
    cast(grantor_master_org_id as text)             as grantor_master_org_id,
    cast(grantor_ein as text)                       as grantor_ein,
    cast(grantor_name as text)                      as grantor_name,
    cast(grantor_state_code as text)                as grantor_state_code,
    cast(grantor_city_norm as text)                 as grantor_city_norm,
    cast(grantee_master_org_id as text)             as grantee_master_org_id,
    cast(grantee_name as text)                      as grantee_name,
    cast(grantee_ein as text)                       as grantee_ein,
    cast(grantee_city as text)                      as grantee_city,
    cast(grantee_state_code as text)                as grantee_state_code,
    cast(grantee_zip as text)                       as grantee_zip,
    cast(irc_section as text)                       as irc_section,
    cast(cash_grant_amount as bigint)               as amount,
    cast(noncash_assistance_amount as bigint)       as noncash_assistance_amount,
    cast(valuation_method as text)                  as valuation_method,
    cast(noncash_description as text)               as noncash_description,
    cast(purpose as text)                           as purpose,
    cast(tax_year as integer)                       as tax_year,
    cast(source_url as text)                        as source_url,
    cast(filing_form as text)                       as filing_form,
    current_timestamp                               as dbt_loaded_at
from resolved r
{% if is_incremental() %}
where not exists (
    select 1
    from {{ this }} t
    where t.grant_id = r.grant_id
      and t.grantor_master_org_id = r.grantor_master_org_id::text
      and t.grantor_state_code is not distinct from r.grantor_state_code::text
      and t.grantor_city_norm is not distinct from r.grantor_city_norm::text
      and t.grantee_master_org_id is not distinct from r.grantee_master_org_id::text
)
{% endif %}
