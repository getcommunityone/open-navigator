{# work_mem 128MB (SET LOCAL, so only this model's transaction): a full build's dedupe sorts ~10M lines, which spilled
   ~3.5 GB of temp files at the 4 MB server default (#3663). #}
{{ config(
    materialized='incremental',
    incremental_strategy='append',
    on_schema_change='append_new_columns',
    indexes=[{'columns': ['filing_key'], 'type': 'btree'}],
    tags=['intermediate', 'money'],
    pre_hook=[
      "set local work_mem = '128MB'",
      "set local max_parallel_workers_per_gather = 4",
      "set local enable_mergejoin = off",
      "{{ drop_stale_grant_filings() }}"
    ]
) }}

/*
    One row per grant line from both filings (990 Schedule I and 990-PF Part XV), before the `grant` mart resolves
    organisations (#1074). It holds the three decisions the two marts share:

      * grant_id: the surrogate hash over the full line grain (the same hash the `grant` mart always used), fully
        identical lines collapsed to one row;
      * is_same_charity_transfer: grantor and grantee have the same core name (a trust paying its own foundation).
        Applied to 990-PF lines only (535 lines): on Schedule I the same rule (35,872 lines) mostly catches a
        university or hospital foundation paying the institution it supports, a separate legal entity, so those
        stay in `grant`. The flag stays in staging for both forms and the lines stay in bronze;
      * is_left_out_transfer: the lines `grant` and `patient_assistance_grant` leave out (990-PF same-charity);
      * patient_assistance_rule_id: the first pattern of the patient_assistance_pattern seed that the line matches.
        Free-medicine lines (patient assistance programs) go to `patient_assistance_grant`, not `grant`;
      * latest filing only (#3791): when a grantor files more than one return for the same tax year and form (an
        amended return), only the latest filing's lines are kept, so an amended return's grants are not counted
        twice. "Latest" is the highest IRS e-file object id in source_url (object ids rise with the date the IRS
        processed the return); a line with no object id loses to one that has it. Identical lines within one
        filing still collapse on grant_id, as before. The bronze rows stay.

    A cheap keyword prefilter keeps the regex patterns off the ~10M lines that cannot match.

    INCREMENTAL by filing (#4054): a full build reads and sorts ~10M lines and took 27 minutes when nothing had changed.
    int_grants__filing lists every filing in bronze with a hash of its lines. A run first deletes the lines of filings that
    are gone, amended, changed or classified by older rules (drop_stale_grant_filings), then reads only the latest filings
    that have no lines here. Load times can't be used: the loaders reload whole files, so every row gets a new one.
    line_rule_version covers the patterns seed and the `line_rules` number in macros/incremental_grants.sql.
*/

with

-- The lines of the latest filing per grantor, tax year and form (#3791) that has no lines here (the stale ones were just
-- deleted), without the ONLY fully-identical duplicates (same grant_id = identical across every grain column).
-- #4129: the filings are a semi-join on the table itself, not a CTE, so the parallel workers share the one big sort (by
-- grant_id) and each keeps its part of it in its own temp files. The filing's hash and rule version are joined after the
-- sort, so they don't widen it.
deduped as (
    select *
    from (
        select l.*, row_number() over (partition by l.grant_id) as _dupe_rn
        from {{ ref('int_grants__source_line') }} l
        where exists (
            select 1 from {{ ref('int_grants__filing') }} f
            where f.filing_key = l.filing_key
              and f.is_latest
              {% if is_incremental() %}
              and not exists (select 1 from {{ this }} t where t.filing_key = f.filing_key)
              {% endif %}
        )
    ) d
    where _dupe_rn = 1
),

classified as (
    select
        l.*,
        case
            when l.is_same_charity_transfer and l.filing_form = '990-PF' then null
            when not (l.grantor_name ~* 'patient|cares'
                      or l.grantee_name ~* 'patient|hipp?aa|portability|prescription'
                      or l.purpose ~* 'drug|medic|prescri|pharma|free product') then null
            else (
                select min(p.pattern_id)
                from {{ ref('patient_assistance_pattern') }} p
                where ((p.field = 'grantee' and l.grantee_name ~* p.pattern)
                    or (p.field = 'purpose' and l.purpose ~* p.pattern)
                    or (p.field = 'grantor' and l.grantor_name ~* p.pattern))
                  and (p.also_grantee is null or l.grantee_name ~* p.also_grantee)
            )
        end as patient_assistance_rule_id
    from deduped l
)

select
    grant_id, grantor_ein, grantor_name, tax_year,
    grantee_name, grantee_ein, grantee_city,
    grantee_state_code, grantee_zip, irc_section,
    cash_grant_amount, noncash_assistance_amount,
    valuation_method, noncash_description, purpose, source_url,
    filing_form, is_same_charity_transfer,
    (is_same_charity_transfer and filing_form = '990-PF') as is_left_out_transfer,
    patient_assistance_rule_id,
    filing_key, filing_hash, line_rule_version
from classified c
inner join (
    select filing_key as key, content_hash as filing_hash, {{ grant_line_rule_version() }} as line_rule_version
    from {{ ref('int_grants__filing') }}
) f on f.key = c.filing_key
