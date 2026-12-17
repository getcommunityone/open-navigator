{{ config(
    materialized='table',
    indexes=[{'columns': ['filing_key'], 'unique': true}],
    tags=['intermediate', 'money'],
    pre_hook=["set local work_mem = '128MB'", "set local max_parallel_workers_per_gather = 4"]
) }}

/*
    Every 990 and 990-PF filing that lists grants, with a hash of its lines (#4054). int_grants__line compares it with
    the filings it already holds, so a run reads only the new and changed ones.

    Grain: one row per filing_key (grantor, tax year, form and IRS e-file object id).

      * content_hash: the same whatever order the lines are loaded in, and different when a line is added, removed or
        changed. A reload of the same file gives the same hash.
      * is_latest: the one filing kept per grantor, tax year and form, so an amended return replaces the original
        (#3791). Object ids are digit strings whose order follows the IRS processing date: compare by length first, then
        text, so a longer id never loses to a shorter one. No object id loses to any.
*/

with

filing as (
    select
        filing_key,
        min(grantor_ein)::text                              as grantor_ein,
        min(tax_year)::integer                              as tax_year,
        min(filing_form)::text                              as filing_form,
        min(coalesce(filing_object_id, ''))::text           as object_key,
        count(*)::integer                                   as line_count,
        sum(hashtextextended(grant_id, 0)::numeric)::text   as content_hash
    from {{ ref('int_grants__source_line') }}
    group by filing_key
)

select
    filing_key,
    grantor_ein,
    tax_year,
    filing_form,
    nullif(object_key, '')                                  as filing_object_id,
    line_count,
    content_hash,
    row_number() over (
        partition by grantor_ein, tax_year, filing_form
        order by length(object_key) desc, object_key desc
    ) = 1                                                   as is_latest
from filing
