/*
    Staging (#5009): Jev's public-safety topic classification and structured rationale signals, one row per
    news_item_id. Landed by ``llm.typesafe.classify_public_safety_news``.

    The bronze table may be missing in a fresh warehouse; the model then builds empty with the same typed columns.
*/

{%- set src = source('bronze', 'bronze_public_safety_news_jev') -%}
{%- set src_exists = execute and adapter.get_relation(
        database=src.database, schema=src.schema, identifier=src.identifier) is not none -%}

{% if src_exists %}
select
    news_item_id::text                            as news_item_id,
    question_version::text                        as question_version,
    model::text                                   as model,
    public_safety_topic::text                     as public_safety_topic,
    topic_confidence::double precision            as topic_confidence,
    topic_probabilities::jsonb                    as topic_probabilities,
    is_serious_public_safety_p::double precision  as is_serious_public_safety_p,
    (is_serious_public_safety_p >= 0.5)::boolean  as is_serious_public_safety,
    is_policy_or_budget_p::double precision       as is_policy_or_budget_p,
    (is_policy_or_budget_p >= 0.5)::boolean       as is_policy_or_budget,
    severity_score::double precision              as severity_score,
    coalesce(source_tags, '{}'::text[])           as source_tags,
    classified_at::timestamptz                    as classified_at
from {{ src }}
where nullif(trim(news_item_id), '') is not null
{% else %}
select
    null::text as news_item_id,
    null::text as question_version,
    null::text as model,
    null::text as public_safety_topic,
    null::double precision as topic_confidence,
    null::jsonb as topic_probabilities,
    null::double precision as is_serious_public_safety_p,
    null::boolean as is_serious_public_safety,
    null::double precision as is_policy_or_budget_p,
    null::boolean as is_policy_or_budget,
    null::double precision as severity_score,
    null::text[] as source_tags,
    null::timestamptz as classified_at
where false
{% endif %}
