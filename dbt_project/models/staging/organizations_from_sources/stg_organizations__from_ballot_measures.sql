/*
    Staging: the organizations a ballot measure names (#1090). Grain: one row per bronze row, which is one
    (measure_id, org_name_normalized), as the loader's primary key keeps it.

    Reads bronze.bronze_organizations_from_ballot_measures when it exists. Until the paid extraction run creates it
    (python -m ingestion.organizations.from_ballot_measures --apply, owner's yes), this builds as an empty,
    typed relation, so dbt runs keep passing and no ballot measure mention is made up.

    span_text is the verbatim text of the ballot measure that names the organization; the loader drops a span that
    is not in its source text, and assert_business_mention_bill_measure_quote_in_source checks it again.

    source() is called before the guard so dbt records the dependency at parse time, when the guard always
    takes the empty branch.
*/

{%- set bronze_rel = source('bronze', 'bronze_organizations_from_ballot_measures') -%}
{%- set bronze_exists = execute and adapter.get_relation(
        database=bronze_rel.database,
        schema=bronze_rel.schema,
        identifier=bronze_rel.identifier) is not none -%}

{% if bronze_exists %}

select
    cast(s.measure_id as text)                               as measure_id,
    nullif(btrim(cast(s.org_name as text)), '')          as org_name,
    nullif(btrim(cast(s.org_name_normalized as text)), '') as org_name_normalized,
    nullif(lower(btrim(cast(s.org_type as text))), '')   as org_type,
    nullif(btrim(cast(s.span_text as text)), '')         as span_text,
    upper(nullif(btrim(cast(s.state_code as text)), '')) as state_code,
    cast(s.extracted_at as timestamptz)                  as extracted_at,
    nullif(btrim(cast(s.model_name as text)), '')        as model_name
from {{ bronze_rel }} as s

{% else %}

select
    cast(null as text)        as measure_id,
    cast(null as text)        as org_name,
    cast(null as text)        as org_name_normalized,
    cast(null as text)        as org_type,
    cast(null as text)        as span_text,
    cast(null as text)        as state_code,
    cast(null as timestamptz) as extracted_at,
    cast(null as text)        as model_name
where false

{% endif %}
