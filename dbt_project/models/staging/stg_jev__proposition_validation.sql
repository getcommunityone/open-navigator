{{ config(materialized='view') }}

/*
    Staging (#1985): the #1792 known-answer result for each (proposition, axis), as the validation harness wrote it
    (llm.typesafe.validate_propositions -> llm.typesafe.proposition_validation_store). One row per (proposition_slug,
    axis, question_version): the latest result for each wording. The summaries join it on the wording their readings
    were made under (#2111), so a result for new wording never marks readings made under old wording, or the reverse.

    validation_passed is the harness's written-passage bar plus its consistency checks (design v4 section 3.5). The
    recorded-outcome and recorded-tally checks from minutes (#1793) are not in it yet.

    Builds as an empty, typed relation until the first results are loaded, so proposition_place_summary keeps
    validation_passed false: an honest "not checked yet".
*/

{%- set bronze = source('bronze', 'bronze_proposition_validation') -%}
{%- set bronze_exists = execute and adapter.get_relation(
        database=bronze.database, schema=bronze.schema, identifier=bronze.identifier) is not none -%}

{% if bronze_exists %}

select distinct on (proposition_slug, axis, question_version)
    proposition_slug::text            as proposition_slug,
    axis::text                        as axis,
    question_version::text            as question_version,
    topic_slug::text                  as topic_slug,
    accuracy::double precision        as accuracy,
    written_passed::boolean           as written_passed,
    consistency_passed::boolean       as consistency_passed,
    validation_passed::boolean        as validation_passed,
    failures::jsonb                   as failures,
    generated_at::timestamptz         as generated_at
from {{ bronze }}
order by proposition_slug, axis, question_version, generated_at desc

{% else %}

select
    null::text             as proposition_slug,
    null::text             as axis,
    null::text             as question_version,
    null::text             as topic_slug,
    null::double precision as accuracy,
    null::boolean          as written_passed,
    null::boolean          as consistency_passed,
    null::boolean          as validation_passed,
    null::jsonb            as failures,
    null::timestamptz      as generated_at
where false

{% endif %}
