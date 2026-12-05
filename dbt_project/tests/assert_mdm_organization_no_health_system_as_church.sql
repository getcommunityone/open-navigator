/*
    Guard for #1227: health systems, hospitals, medical centers, urgent care
    centers, and hospices from religious-order HIFLD/IRS group exemptions must
    not be classified as `org_type = 'church'` in public.mdm_organization.
*/
select
    master_org_id,
    org_name,
    org_type,
    org_subtype
from {{ ref('mdm_organization') }}
where org_type = 'church'
  and {{ is_healthcare_org_name('org_name') }}
