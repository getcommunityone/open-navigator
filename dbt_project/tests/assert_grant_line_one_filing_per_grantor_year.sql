/*
    #3791: an amended 990 / 990-PF must not double-count grants. int_grants__line (and so `grant` and
    `patient_assistance_grant`) keeps one filing per grantor, tax year and form: the latest e-file object id.
    Returns every grantor, tax year and form whose lines come from more than one filing. No reviewed exceptions yet;
    add one here (with the issue that reviewed it) if a real case such as a short-year return needs two filings.
*/

select
    grantor_ein,
    tax_year,
    filing_form,
    count(distinct coalesce(filing_object_id, source_url, '')) as filings
from (
    select
        grantor_ein, tax_year, filing_form, source_url,
        substring(source_url from '([0-9]{8,32})[^/]*$') as filing_object_id
    from {{ ref('int_grants__line') }}
) l
group by grantor_ein, tax_year, filing_form
having count(distinct coalesce(filing_object_id, source_url, '')) > 1
