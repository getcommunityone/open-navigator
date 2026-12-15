-- Regression test for #3417: a free-tier call in llm_call_cost always has billed_usd = 0.
select
    llm_call_id,
    api_key_tier,
    list_usd,
    billed_usd
from {{ ref('llm_call_cost') }}
where lower(trim(coalesce(api_key_tier, ''))) = 'free'
  and billed_usd is distinct from 0
