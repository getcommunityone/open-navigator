-- #4088: two payment sources for one provider must not cover the same day, or a call would be counted twice.
select a.provider, a.from_date, b.from_date as overlapping_from_date
from {{ ref('llm_payment_source') }} a
join {{ ref('llm_payment_source') }} b
    on b.provider = a.provider
   and b.from_date > a.from_date
   and (a.to_date is null or b.from_date <= a.to_date)
