{{ config(materialized='view') }}

/*
    Staging (#5230): one row per application entry on a foundation's newest Form 990-PF (Part XIV line 2). A filing with
    the "only makes contributions to preselected charitable organizations" box ticked, or with nothing filled in, has one
    row with null texts. The contact's name, address, phone and email stay in bronze.

    Reads bronze.bronze_990pf_application_info, landed by ingestion.givingtuesday.pf_application.
*/

select
    b.foundation_ein::text                                                              as foundation_ein,
    b.tax_year::integer                                                                 as tax_year,
    b.source_url::text                                                                  as source_url,
    b.only_preselected::boolean                                                         as only_preselected,
    coalesce(e.entry_number, 0)::integer                                                as entry_number,
    nullif(btrim(regexp_replace(e.entry ->> 'SubmissionDeadlinesTxt', '\s+', ' ', 'g')), '')    as deadline_text,
    nullif(btrim(regexp_replace(e.entry ->> 'RestrictionsOnAwardsTxt', '\s+', ' ', 'g')), '')   as restriction_text,
    nullif(btrim(regexp_replace(e.entry ->> 'FormAndInfoAndMaterialsTxt', '\s+', ' ', 'g')), '') as application_form_text,
    b.fetched_at::date                                                                  as fetched_on
from {{ source('bronze', 'bronze_990pf_application_info') }} as b
left join lateral jsonb_array_elements(b.application_info) with ordinality as e (entry, entry_number) on true
