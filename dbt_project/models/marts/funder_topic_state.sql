{{ config(materialized='table', pre_hook=["set local work_mem = '128MB'"]) }}

/*
    gold.funder_topic_state (#2838): who funds job and workforce nonprofits, by the state the money went to. One row per
    (funder EIN, topic, recipient state), from the grants charities (Form 990, Schedule I) and private foundations (Form
    990-PF) reported to the IRS for the three most recent tax years in `grant`. One topic today: jobs-and-workforce.

    A grant counts when either holds:
      * the recipient's EIN is a nonprofit whose NTEE group is J (Employment);
      * its stated purpose names job training, placement, readiness, an apprenticeship or workforce development. The word
        "workforce" alone is not enough: it also finds workforce housing and hospital staff burnout.
    A 990-PF gives no recipient EIN, so a private foundation's grant counts only by its purpose. We don't match those on
    the recipient's name: it put University of Washington research grants under jobs.

    Left out, because the money stays in one organization: the same name on both sides (is_same_charity, or one name
    inside the other, unless that shared name is only a place), one name starting with the other's initials (American
    Welding Society to AWS Foundation), Goodwill to Goodwill, and two organizations that each report a grant to the other.
    Also left out: a recipient named as a private company (LLC, LP, Holdings), and lines with no amount.

    The newest years are only partly filed, so a total is what we hold so far. Never compare it across years.

    PK : (grantor_ein, topic_slug, grantee_state_code)
    FK : grantor_master_org_id -> mdm_organization
*/

{% set core %}\m(INDUSTRIES|SERVICES|ENTERPRISES)\M{% endset %}

with recent as (
    select max(tax_year) - 2 as first_year from {{ ref('grant') }}
),

job_nonprofit as (
    select ein from {{ ref('mdm_organization_nonprofit') }} where ntee_code ilike 'J%' and ein is not null
),

-- the ILIKE list lets the text index find the candidates; the exact phrases then decide
by_purpose as materialized (
    select g.grant_id
    from {{ ref('grant') }} as g
    where g.tax_year >= (select first_year from recent)
      and g.purpose ilike any (array['%job%', '%workforce%', '%career%', '%vocational%', '%employment%', '%apprentic%',
                                     '%workplace%', '%occupational%'])
      and g.purpose ~* '\m(job|career|vocational|employment|workplace|occupational)[ -]?(and [a-z]+ )?(training|placement|readiness|skills)\M|\mworkforce[ -](and [a-z]+ )?(development|training|readiness|investment|innovation|board|programs?|initiatives?|pipeline|skills|education)\M|\mapprenticeships?\M|\mjob seekers?\M'
),

matched as materialized (
    select
        g.grant_id, g.grantor_ein, g.grantor_master_org_id, g.grantor_name, g.grantee_name, g.grantee_ein,
        g.grantee_state_code, g.amount, g.tax_year, g.source_url, g.dbt_loaded_at
    from {{ ref('grant') }} as g
    left join job_nonprofit as j on j.ein = g.grantee_ein
    left join by_purpose as p on p.grant_id = g.grant_id
    where g.tax_year >= (select first_year from recent)
      and (j.ein is not null or p.grant_id is not null)
      and g.amount > 0
      and g.grantor_ein is not null
      and coalesce(g.grantee_name, '') !~* '\m(LLC|L\.L\.C|LP|HOLDINGS)\M'
),

core as (
    select
        m.*,
        btrim(regexp_replace({{ charity_core('m.grantor_name') }}, '{{ core }}', '', 'g')) as grantor_core,
        btrim(regexp_replace({{ charity_core('m.grantee_name') }}, '{{ core }}', '', 'g')) as grantee_core
    from matched as m
),

place_name as (
    select distinct upper(regexp_replace(name, '[^A-Za-z0-9]+', ' ', 'g')) as name from {{ ref('jurisdictions') }}
    union
    select distinct upper(state_name) from {{ ref('jurisdictions') }} where state_name is not null
),

outside as (
    select c.*
    from core as c
    where not {{ is_same_charity('c.grantor_name', 'c.grantee_name') }}
      and not (c.grantor_name ~* 'goodwill' and coalesce(c.grantee_name, '') ~* 'goodwill')
      and not coalesce(
          length(c.grantor_core) >= 4
          and length(c.grantee_core) >= 4
          and (starts_with(c.grantee_core || ' ', c.grantor_core || ' ')
               or starts_with(c.grantor_core || ' ', c.grantee_core || ' '))
          and least(c.grantor_core, c.grantee_core) not in (select name from place_name where name is not null), false)
      -- initials of three letters or more: AMERICAN WELDING SOCIETY -> AWS
      and not coalesce(
          (length(regexp_replace(c.grantor_core, '(\w)\w*\s*', '\1', 'g')) >= 3
           and split_part(c.grantee_core, ' ', 1) = regexp_replace(c.grantor_core, '(\w)\w*\s*', '\1', 'g'))
          or (length(regexp_replace(c.grantee_core, '(\w)\w*\s*', '\1', 'g')) >= 3
              and split_part(c.grantor_core, ' ', 1) = regexp_replace(c.grantee_core, '(\w)\w*\s*', '\1', 'g')), false)
      and not exists (
          select 1 from matched as back
          where back.grantor_ein = c.grantee_ein and back.grantee_ein = c.grantor_ein
      )
)

select
    o.grantor_ein::text                                                              as grantor_ein,
    'jobs-and-workforce'::text                                                       as topic_slug,
    o.grantee_state_code::text                                                       as grantee_state_code,
    s.state::text                                                                    as grantee_state,
    (array_agg(o.grantor_master_org_id order by o.tax_year desc, o.grant_id))[1]::text as grantor_master_org_id,
    (array_agg(o.grantor_name order by o.tax_year desc, o.grant_id))[1]::text         as grantor_name,
    sum(o.amount)::numeric                                                           as total_amount,
    count(*)::integer                                                                as grant_count,
    min(o.tax_year)::integer                                                         as first_tax_year,
    max(o.tax_year)::integer                                                         as latest_tax_year,
    (array_agg(o.source_url order by o.tax_year desc, o.amount desc, o.grant_id))[1]::text as sample_source_url,
    max(o.dbt_loaded_at)::date                                                       as as_of
from outside as o
join (select state_code, min(state_name) as state from {{ ref('jurisdictions') }} where state_name is not null group by state_code) as s
    on s.state_code = o.grantee_state_code
group by o.grantor_ein, o.grantee_state_code, s.state
