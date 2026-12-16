{{ config(materialized='ephemeral', tags=['intermediate', 'money']) }}

/*
    Every grant line of both filings, 990 Schedule I and 990-PF Part XV, with its grant_id and the filing it belongs to
    (#4054). Shared by int_grants__filing and int_grants__line so both name a filing the same way.

      * grant_id: the surrogate hash over the full line grain (identical lines share it).
      * filing_key: one filing of one grantor, tax year and form. The IRS e-file object id in source_url tells filings
        apart; lines with no object id count as one filing.

    Both legs of the union must have the same column types: the 990 amounts are bigint in staging and the 990-PF ones
    numeric. With a difference Postgres can't split the work after the union across processes. The text of the number,
    and so grant_id, is the same either way.
*/

select
    l.*,
    md5(
        coalesce(l.grantor_ein::text, '') || '|' || coalesce(l.tax_year::text, '') || '|' || l.filing_form || '|'
        || coalesce(l.filing_object_id, '')
    ) as filing_key
from (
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
            cash_grant_amount::numeric as cash_grant_amount,
            noncash_assistance_amount::numeric as noncash_assistance_amount,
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
) l
