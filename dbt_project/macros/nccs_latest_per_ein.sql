{#-
  One NCCS organization per EIN, from the complete history table (#3969).

  bronze.bronze_organizations_nonprofits_nccs was rebuilt in December 2026 from a table that keeps only some columns:
  no county, address ZIP or Census area, and 125,956 EINs lost their leading zeros. The history table
  (bronze_organizations_nonprofits_nccs_history, landed by ingestion.nccs.bulk) keeps every column. This macro returns
  a subquery over it with the newest org_year_last per EIN and the EIN padded to 9 digits, so it joins to IRS EINs.
  int_nonprofits_unified follows the same pattern (#3827).

  Use it in a FROM clause: FROM {{ nccs_latest_per_ein() }} AS nccs
-#}
{% macro nccs_latest_per_ein() %}
    {%- set passthrough = [
        'ein2', 'ntee_irs', 'ntee_nccs', 'nteev2',
        'nccs_level_1', 'nccs_level_2', 'nccs_level_3',
        'f990_org_addr_city', 'f990_org_addr_state', 'f990_org_addr_zip', 'f990_org_addr_street',
        'census_cbsa_fips', 'census_cbsa_name', 'census_block_fips', 'census_urban_area',
        'census_state_abbr', 'census_county_name', 'org_addr_full', 'org_addr_match',
        'latitude', 'longitude', 'geocoder_score', 'geocoder_match',
        'bmf_subsection_code', 'bmf_status_code', 'bmf_pf_filing_req_code', 'bmf_organization_code',
        'bmf_income_code', 'bmf_group_exempt_num', 'bmf_foundation_code', 'bmf_filing_req_code',
        'bmf_deductibility_code', 'bmf_classification_code', 'bmf_asset_code', 'bmf_affiliation_code',
        'org_ruling_date', 'org_fiscal_year', 'org_ruling_year', 'org_year_first', 'org_year_last',
        'org_year_count', 'org_pers_ico', 'org_name_sec', 'org_name_current', 'org_fiscal_period',
        'f990_total_revenue_recent', 'f990_total_income_recent',
        'f990_total_assets_recent', 'f990_total_expenses_recent',
        'loaded_at',
    ] -%}
    (
        SELECT DISTINCT ON (lpad(trim(ein), 9, '0'))
            id,
            lpad(trim(ein), 9, '0') AS ein,
            {%- for col in passthrough %}
            {{ col }}{{ "," if not loop.last }}
            {%- endfor %}
        FROM {{ source('bronze', 'bronze_organizations_nonprofits_nccs_history') }}
        WHERE ein IS NOT NULL AND trim(ein) <> ''
        ORDER BY lpad(trim(ein), 9, '0'), org_year_last DESC NULLS LAST, id DESC
    )
{% endmacro %}
