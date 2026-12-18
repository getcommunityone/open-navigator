/*
    LLM cost by day (#2072). Grain: one row per (usage_date UTC, provider, model, api_mode,
    stage, paid_with). Rolls up llm_call_cost. Admin data: gold only, never published to public.

    A null provider, model, api_mode, stage or paid_with is '(none)' so the primary key holds.
    cost_usd (list) and billed_usd sum only the priced calls; unpriced_call_count says how many calls that worked it
    leaves out, so a day with unpriced calls reads as a lower bound. A failed call is in failed_call_count instead:
    it returned nothing to price (#4088). A token sum is null when no call that
    day reported that count. cost_usd is null when no call that day was priced.
*/

select
    cast(called_at at time zone 'UTC' as date)           as usage_date,
    coalesce(provider, '(none)')                          as provider,
    coalesce(model, '(none)')                             as model,
    coalesce(api_mode, '(none)')                          as api_mode,
    coalesce(stage, '(none)')                             as stage,
    coalesce(paid_with, '(none)')                         as paid_with,
    cast(count(*) as integer)                             as call_count,
    cast(count(cost_usd) as integer)                      as priced_call_count,
    cast(count(*) filter (where billed_usd is null and is_ok is not false) as integer) as unpriced_call_count,
    cast(count(*) filter (where is_ok is false) as integer) as failed_call_count,
    cast(sum(input_token_count) as bigint)                as input_token_count,
    cast(sum(cached_input_token_count) as bigint)         as cached_input_token_count,
    cast(sum(output_token_count) as bigint)               as output_token_count,
    cast(sum(thinking_token_count) as bigint)             as thinking_token_count,
    cast(sum(cost_usd) as numeric(14, 6))                 as cost_usd,
    cast(sum(list_usd) as numeric(14, 6))                 as list_usd,
    cast(sum(billed_usd) as numeric(14, 6))               as billed_usd
from {{ ref('llm_call_cost') }}
group by 1, 2, 3, 4, 5, 6
