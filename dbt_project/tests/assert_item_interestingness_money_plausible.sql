-- Plausibility check on public.item_interestingness.net_dollar_impact (#1622).
-- Returns any decision whose served dollar impact:
--   1. exceeds 10x a non-rate dollar figure (>= $100) explicitly stated in its title, OR
--   2. is >= $1B and exceeds 2x a non-rate dollar figure stated in its summary, OR
--   3. is >= $1B without passing civic_is_plausible_billion_decision (budget/capital/
--      bond/tax-levy subject, not a statewide/national/class-action opt-in, and
--      corroborated by a >= $500M figure in its own title or summary), OR
--   4. is exactly 100x a dollar figure with cents stated in its title or summary
--      ("$258,559.25" served as 25,855,925: the cents lost their decimal point, #2091).
-- Passes when zero rows are returned.

with parsed as (
    select
        event_decision_id,
        jurisdiction_name,
        state_code,
        title,
        summary,
        net_dollar_impact,
        {{ civic_max_stated_dollar('title') }} as title_max_dollar,
        {{ civic_max_stated_dollar('summary') }} as summary_max_dollar
    from {{ ref('item_interestingness') }}
    where net_dollar_impact is not null
),
checked as (
    select
        event_decision_id,
        jurisdiction_name,
        state_code,
        title,
        net_dollar_impact,
        title_max_dollar,
        summary_max_dollar,
        {{ civic_is_plausible_billion_decision('title', 'summary', 'title_max_dollar', 'summary_max_dollar') }} as allows_billion,
        {{ civic_cents_inflated_amount('net_dollar_impact', "coalesce(title, '') || ' ' || coalesce(summary, '')") }} as cents_inflated
    from parsed
)
select
    event_decision_id,
    jurisdiction_name,
    state_code,
    title,
    net_dollar_impact,
    title_max_dollar,
    summary_max_dollar,
    case
        when title_max_dollar is not null and abs(net_dollar_impact) > 10 * title_max_dollar
            then 'exceeds_10x_title_amount'
        when abs(net_dollar_impact) >= 1000000000
             and summary_max_dollar is not null
             and abs(net_dollar_impact) > 2 * summary_max_dollar
            then 'exceeds_2x_summary_billion_amount'
        when abs(net_dollar_impact) >= 1000000000 and not allows_billion
            then 'implausible_billion_plus'
        when cents_inflated
            then 'exactly_100x_stated_cents_amount'
    end as failure_reason
from checked
where (title_max_dollar is not null and abs(net_dollar_impact) > 10 * title_max_dollar)
   or (
       abs(net_dollar_impact) >= 1000000000
       and summary_max_dollar is not null
       and abs(net_dollar_impact) > 2 * summary_max_dollar
   )
   or (abs(net_dollar_impact) >= 1000000000 and not allows_billion)
   or cents_inflated
