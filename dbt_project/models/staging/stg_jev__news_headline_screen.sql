/*
    Staging (#1803): Jev's reading of a news headline, one row per news_item_id. Jev is a classifier (a probability,
    no text): it read the headline and the outlet's name and answered one question, whether the headline reports a
    local government body considering, voting on or holding a meeting about something. This model only types the
    answer and draws the yes/no line at 0.5; it classifies nothing.

    The answers were checked against 70 hand-labelled headlines before the first run
    (packages/llm/src/llm/typesafe/gold/news_headline_gold.json); the question's wording is in
    llm.typesafe.screen_news_headlines and question_version is its hash.

    The bronze table may be missing in a fresh warehouse; the model then builds empty.
*/

{%- set src = source('bronze', 'bronze_news_item_screen_jev') -%}
{%- set src_exists = execute and adapter.get_relation(
        database=src.database, schema=src.schema, identifier=src.identifier) is not none -%}

{% if src_exists %}
select
    news_item_id::text                                   as news_item_id,
    question_version::text                               as question_version,
    model::text                                          as model,
    is_local_government_action_p::double precision       as is_local_government_action_p,
    (is_local_government_action_p >= 0.5)::boolean       as is_local_government_action,
    screened_at::timestamptz                             as screened_at
from {{ src }}
where nullif(trim(news_item_id), '') is not null
  and is_local_government_action_p is not null
{% else %}
select
    null::text as news_item_id, null::text as question_version, null::text as model,
    null::double precision as is_local_government_action_p, null::boolean as is_local_government_action,
    null::timestamptz as screened_at
where false
{% endif %}
