{{ config(materialized='view') }}

/*
    Staging: people from CivicPatch / CivicMirror Civic-Data (CC0), #2480.

    Source: bronze.bronze_officials_civicpatch_person (ingestion.civicpatch.civic_data).
    GRAIN: one row per person (person_id is the OCD person id).
    Carries the review state (verification_status: unverified / machine-extracted /
    volunteer-verified / disputed) so the UI can say how far to trust a record.
*/

select
    person_id,
    nullif(trim(name), '')                                  as full_name,
    nullif(trim(contact ->> 'phone'), '')                   as phone,
    nullif(lower(trim(contact ->> 'email')), '')            as email,
    nullif(trim(contact ->> 'profile_url'), '')             as profile_url,
    coalesce(nullif(trim(verification ->> 'status'), ''), 'unverified') as verification_status,
    nullif(trim(sources -> 0 ->> 'url'), '')                as source_url,
    nullif(trim(sources -> 0 ->> 'retrieved'), '')          as source_retrieved
from {{ source('bronze', 'bronze_officials_civicpatch_person') }}
