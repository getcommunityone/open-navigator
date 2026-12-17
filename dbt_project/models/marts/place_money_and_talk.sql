{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'civic', 'money'],
        contract={'enforced': true}
    )
}}

/*
public.place_money_and_talk (#4226): for one government, each budget category's share of what it spends beside its share
of the decisions its meetings made, for a town's Government tab.

GRAIN  : one row per (jurisdiction_id, budget_category), for the seven categories in the budget_category_theme seed.
MONEY  : jurisdiction_finance_category for the government's own budget, matched by jurisdiction_id (the latest fiscal
         year held; only fiscal year 2020 or later). share_pct is of its direct spending, "Other & Debt" included.
TALK   : topic_money_and_talk decision_count since 2020-01-01. decision_share_pct is of all the government's themed
         decisions in that time, including themes with no budget category of their own.
GATE   : a government is in only when it has both, and at least 20 themed decisions since 2020, so a share isn't drawn
         from a handful of votes.
The money side is never topic_money_and_talk.spend_amount: that sums the dollar figures of decisions, denied and private
projects included, and is not what a government spends (#4217).
*/

with fin as (
    select jurisdiction_finance_id, jurisdiction_id, state_code, fiscal_year
    from (
        select f.*, row_number() over (
            partition by f.jurisdiction_id order by f.fiscal_year desc, f.jurisdiction_finance_id
        ) as rn
        from {{ ref('jurisdiction_finance') }} f
        where f.jurisdiction_id is not null and f.fiscal_year >= 2020 and f.direct_expenditure > 0
    ) ranked
    where rn = 1
),

talk as (
    select t.jurisdiction_id, s.budget_category, t.decision_count, t.month
    from {{ ref('topic_money_and_talk') }} t
    left join {{ ref('budget_category_theme') }} s on s.canonical_theme = t.canonical_theme
    where t.month >= date '2020-01-01'
),

talk_total as (
    select jurisdiction_id, sum(decision_count) as total_decisions, min(month) as first_month, max(month) as last_month
    from talk
    group by jurisdiction_id
    having sum(decision_count) >= 20
),

talk_by_category as (
    select jurisdiction_id, budget_category, sum(decision_count) as decision_count
    from talk
    where budget_category is not null
    group by jurisdiction_id, budget_category
)

select
    {{ dbt_utils.generate_surrogate_key(['f.jurisdiction_id', 'c.category']) }}::text  as place_money_and_talk_id,
    f.jurisdiction_id::text                                                          as jurisdiction_id,
    f.state_code::text                                                               as state_code,
    c.category::text                                                                 as budget_category,
    f.fiscal_year::integer                                                           as fiscal_year,
    c.amount::bigint                                                                 as budget_amount,
    round(c.share_pct, 1)::numeric                                                   as budget_share_pct,
    coalesce(k.decision_count, 0)::integer                                           as decision_count,
    round(100.0 * coalesce(k.decision_count, 0) / tt.total_decisions, 1)::numeric    as decision_share_pct,
    tt.total_decisions::integer                                                      as total_decisions,
    tt.first_month::date                                                             as first_month,
    tt.last_month::date                                                              as last_month
from fin f
join talk_total tt on tt.jurisdiction_id = f.jurisdiction_id
join {{ ref('jurisdiction_finance_category') }} c on c.jurisdiction_finance_id = f.jurisdiction_finance_id
join (select distinct budget_category from {{ ref('budget_category_theme') }}) cats on cats.budget_category = c.category
left join talk_by_category k on k.jurisdiction_id = f.jurisdiction_id and k.budget_category = c.category
where c.amount is not null
