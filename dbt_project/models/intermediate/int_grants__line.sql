{# work_mem 128MB (SET LOCAL, so only this model's transaction): the row_number() dedupe sorts ~10M lines, which spilled
   ~3.5 GB of temp files at the 4 MB server default (#3663). #}
{{ config(
    materialized='table',
    tags=['intermediate', 'money'],
    pre_hook=["set local work_mem = '128MB'"]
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
*/

with

-- Read twice (the filing list, then the lines), so never materialized: a copy of ~10M wide lines passes the 5 GB
-- temp_file_limit.
lines as not materialized (
    select
        {{ dbt_utils.generate_surrogate_key([
            'grantor_ein', 'grantor_name', 'tax_year',
            'grantee_name', 'grantee_ein', 'grantee_city',
            'grantee_state_code', 'grantee_zip', 'irc_section',
            'cash_grant_amount', 'noncash_assistance_amount',
            'valuation_method', 'noncash_description', 'purpose', 'source_url'
        ]) }}                                          as grant_id,
        grantor_ein, grantor_name, tax_year,
        grantee_name, grantee_ein, grantee_city,
        grantee_state_code, grantee_zip, irc_section,
        cash_grant_amount, noncash_assistance_amount,
        valuation_method, noncash_description, purpose, source_url,
        filing_form, is_same_charity_transfer,
        substring(source_url from '([0-9]{8,32})[^/]*$')  as filing_object_id
    from (
        select
            grantor_ein, grantor_name, tax_year,
            grantee_name, grantee_ein, grantee_city,
            grantee_state_code, grantee_zip, irc_section,
            cash_grant_amount, noncash_assistance_amount,
            valuation_method, noncash_description, purpose, source_url,
            '990'::text as filing_form, is_same_charity_transfer
        from {{ ref('stg_grants_gt990__schedule_i') }}
        union all
        select
            grantor_ein, grantor_name, tax_year,
            grantee_name, grantee_ein, grantee_city,
            grantee_state_code, grantee_zip, irc_section,
            cash_grant_amount, noncash_assistance_amount,
            valuation_method, noncash_description, purpose, source_url,
            '990-PF'::text as filing_form, is_same_charity_transfer
        from {{ ref('stg_grants_gt990pf__grants') }}
    ) u
),

-- #3791: keep only the latest filing per grantor, tax year and form (an amended return replaces the original).
-- Object ids are digit strings: compare by length first, then text, so a longer id never loses to a shorter one.
-- It sorts the short list of filings and joins back: a window over all ~10M wide lines spilled past temp_file_limit.
-- The keys are coalesced so the join can hash (a missing value matches a missing value, as a window partition does).
best_filing as (
    select distinct on (grantor_key, year_key, filing_form)
        grantor_key, year_key, filing_form, object_key
    from (
        select distinct
            coalesce(grantor_ein::text, '')  as grantor_key,
            coalesce(tax_year::text, '')     as year_key,
            filing_form,
            coalesce(filing_object_id, '')   as object_key
        from lines
    ) f
    order by grantor_key, year_key, filing_form, length(object_key) desc, object_key desc
),

latest_filing as (
    select l.*
    from lines l
    inner join best_filing b
        on b.grantor_key = coalesce(l.grantor_ein::text, '')
       and b.year_key = coalesce(l.tax_year::text, '')
       and b.filing_form = l.filing_form
       and b.object_key = coalesce(l.filing_object_id, '')
),

-- Drop ONLY fully-identical duplicate lines (same grant_id = identical across every grain column).
deduped as (
    select *
    from (select *, row_number() over (partition by grant_id) as _dupe_rn from latest_filing) d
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
    patient_assistance_rule_id
from classified
