{{ config(
    materialized='table',
    tags=['marts', 'health', 'money', 'serving'],
    indexes=[
      {'columns': ['grantor_master_org_id']},
      {'columns': ['grantor_ein']},
      {'columns': ['tax_year']},
      {'columns': ['amount DESC NULLS LAST']}
    ]
) }}

/*
    Mart: public.patient_assistance_grant (#1074, owner decision 2026-12-09). Free medicine: grant lines paid by
    patient assistance programs (Sanofi Cares, Genentech Patient Foundation, Johnson & Johnson Patient Assistance
    Foundation and others), tracked here and not in `grant`. "Free medicine is a huge part of health care."

    Grain: one row per grant line (grant_id, the same hash the `grant` mart uses). The line is classified by the
    patient_assistance_pattern seed: matched_rule_id, matched_field and matched_pattern say which pattern took it.
    Amounts are as filed on the 990 or 990-PF; most of these filers report the value of the drugs given, with the
    grantee given as a description ("Eligible Patients (See Schedule #2)") rather than an organisation, so
    grantee_name is text as filed and there is no grantee org id. Transfers from a charity to itself are excluded,
    as in `grant`.

    grantor_master_org_id is resolved from the filer EIN through mdm_organization_nonprofit; it is NULL when the
    EIN has no master record (the FK is enforced for non-null values).
*/

select
    l.grant_id::text                                    as grant_id,
    am.master_org_id::text                              as grantor_master_org_id,
    l.grantor_ein::text                                 as grantor_ein,
    l.grantor_name::text                                as grantor_name,
    l.grantee_name::text                                as grantee_name,
    l.grantee_city::text                                as grantee_city,
    l.grantee_state_code::text                          as grantee_state_code,
    l.cash_grant_amount::bigint                         as amount,
    l.purpose::text                                     as purpose,
    l.tax_year::integer                                 as tax_year,
    l.filing_form::text                                 as filing_form,
    l.source_url::text                                  as source_url,
    p.pattern_id::integer                               as matched_rule_id,
    p.field::text                                       as matched_field,
    p.pattern::text                                     as matched_pattern,
    current_timestamp                                   as dbt_loaded_at
from {{ ref('int_grants__line') }} l
join {{ ref('patient_assistance_pattern') }} p
    on p.pattern_id = l.patient_assistance_rule_id
left join {{ ref('mdm_organization_nonprofit') }} am
    on am.ein = l.grantor_ein
    and am.ein is not null
where l.patient_assistance_rule_id is not null
  and not l.is_left_out_transfer
