/*
Helpers for the civic interestingness score.

  * civic_component_weights()      -> a one-row CTE body that pivots the
                                      interestingness_weights seed to one column
                                      per component (so weights are tunable via the
                                      seed, never hardcoded in a model).
  * civic_outcome_polarity(expr)   -> +1 / 0 / -1 sign for a decision `outcome`
                                      string, used by the `surprise` (reversal)
                                      component.
  * civic_max_stated_dollar(expr)  -> largest non-rate dollar figure (>= $100)
                                      written in `expr`, ignoring per-unit rates
                                      like "$60/month" or "$150,000 per unit" (#1622).
  * civic_cents_inflated_amount(amount_expr, text_expr)
                                   -> true iff |amount| is exactly 100x a dollar
                                      figure with non-zero cents written in
                                      `text_expr` ("$258,559.25" stored as
                                      25,855,925): the cents lost their decimal
                                      point upstream (#2091).
  * civic_is_plausible_billion_decision(title_expr, summary_expr)
                                   -> true iff a >= $1B local-decision impact is
                                      corroborated by the decision's own text and
                                      fiscal subject (not a statewide/national
                                      opt-in or uncorroborated mega-number, #1622).
  * rank_for_user(...)             -> serving-layer query: ranks
                                      public.item_interestingness for one lens +
                                      user location, applying the lens eligibility
                                      filter, time window, and a PER-REQUEST
                                      proximity boost (proximity never lives in the
                                      static score). See analyses/ for usage.

Keep the component list here in sync with seeds/interestingness_weights.csv and
the component columns emitted by item_interestingness.
*/

{% macro civic_component_weights() -%}
select
    max(case when component = 'conflict'   then weight else 0 end) as w_conflict,
    max(case when component = 'money'      then weight else 0 end) as w_money,
    max(case when component = 'novelty'    then weight else 0 end) as w_novelty,
    max(case when component = 'engagement' then weight else 0 end) as w_engagement,
    max(case when component = 'surprise'   then weight else 0 end) as w_surprise,
    max(case when component = 'urgency'    then weight else 0 end) as w_urgency,
    max(case when component = 'buried'     then weight else 0 end) as w_buried,
    nullif(sum(weight), 0)                                         as w_total
from {{ ref('interestingness_weights') }}
{%- endmacro %}


{% macro civic_outcome_polarity(expr) -%}
{#- #4522: a refused or negated approval is checked before approval, so "Disapproved", "Not accepted" and "Failed to
    pass" are -1, not +1. An outcome that names both an approval and a refusal ("Amendment failed; original motion
    approved", "Approved in part, denied in part") or an approval word with no vote ("no formal vote taken on budget
    adoption") is 0: it isn't one sign. A recommendation is never a decision. Refusal words start a word, so
    "acceptable" or "equitable" no longer read as "table". Same words as api/routes/money_flow.py outcome_is_approved. -#}
case
    when {{ expr }} is null then 0
    when lower({{ expr }}) ~ 'recommend' then 0
    when lower({{ expr }}) ~ '(disapprov|unapprov|\mnot\s+(be\s+|been\s+)?(approv|adopt|pass|accept|authoriz|award|ratif)|n''t\s+(be\s+)?(approv|adopt|pass|accept)|\mfail(ed|s)?\s+to\s+(be\s+)?(pass|adopt|approv|carry))' then -1
    when lower({{ expr }}) ~ '(approv|adopt|pass|authoriz|award|grant|ratif|confirm|accept)'
        and lower({{ expr }}) ~ '(\mden(y|ied)|\mreject|\mfail|\mdefeat|\mtabl|\mdefer|\mwithdr[ae]w|\mpostpon|\mno\s+(formal\s+)?(action|vote))' then 0
    when lower({{ expr }}) ~ '(approv|adopt|pass|authoriz|award|grant|ratif|confirm|accept)' then 1
    when lower({{ expr }}) ~ '(\mden(y|ied)|\mreject|\mfail|\mdefeat|\mtabl|\mdefer|\mcontinu|\mwithdr[ae]w|\mpostpon|\mveto)' then -1
    else 0
end
{%- endmacro %}


{% macro civic_max_stated_dollar(expr) -%}
(
    select max(v.amt)
    from regexp_matches(
        coalesce({{ expr }}, ''),
        '\$\s*((?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?)(?:(?:\s*[-–—]\s*|\s+to\s+)\$?\s*((?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?))?(?:([tbmk])(?![a-z])|\s*(trillion|billion|million|thousand)(?![a-z]))?(\s*(?:/|per\s+)(?:hr|hour|mo|month|wk|week|day|yr|year|unit|person|resident|capita|household|ton|acre|sq|square|foot|ft|kwh|gal|gallon|mile|student|child|employee|member|parcel|lot|trip|visit|ticket|citation|bed|room|seat|sf)(?![a-z]))?',
        'gi'
    ) as m
    cross join lateral (
        values (
            replace(coalesce(m[2], m[1]), ',', '')::numeric
            * case lower(coalesce(m[3], m[4], ''))
                when 't' then 1000000000000::numeric
                when 'trillion' then 1000000000000::numeric
                when 'b' then 1000000000::numeric
                when 'billion' then 1000000000::numeric
                when 'm' then 1000000::numeric
                when 'million' then 1000000::numeric
                when 'k' then 1000::numeric
                when 'thousand' then 1000::numeric
                else 1::numeric
            end
        )
    ) as v(amt)
    where m[5] is null
      and v.amt >= 100
)
{%- endmacro %}


{#- #2091: an amount whose cents lost their decimal point is exactly 100x a
    "$x,xxx.cc" figure in the decision's own text. Only non-zero cents count:
    "$1,000.00" next to a real $100,000 item is not evidence of a lost point. -#}
{% macro civic_cents_inflated_amount(amount_expr, text_expr) -%}
exists (
    select 1
    from regexp_matches(
        coalesce({{ text_expr }}, ''),
        '\$\s*((?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\.[0-9]{2})(?![0-9])',
        'g'
    ) as m
    cross join lateral (values (replace(m[1], ',', '')::numeric)) as v(stated)
    where v.stated % 1 <> 0
      and abs({{ amount_expr }}) = v.stated * 100
)
{%- endmacro %}


{% macro civic_is_plausible_billion_decision(title_expr, summary_expr, title_max_expr=none, summary_max_expr=none) -%}
(
    (coalesce({{ title_expr }}, '') || ' ' || coalesce({{ summary_expr }}, ''))
        ~* '\y(budget|appropriat[a-z]*|capital\s+(?:plan|program|budget|improvement)|bond\s+(?:issue|issuance|measure|package)|spending\s+plan|tax\s+levy)\y'
    and (coalesce({{ title_expr }}, '') || ' ' || coalesce({{ summary_expr }}, ''))
        !~* '\y(state-?wide|nation-?wide|national|class\s+action|opt-?in)\y'
    and greatest(
        coalesce({{ title_max_expr if title_max_expr is not none else civic_max_stated_dollar(title_expr) }}, 0),
        coalesce({{ summary_max_expr if summary_max_expr is not none else civic_max_stated_dollar(summary_expr) }}, 0)
    ) >= 500000000
)
{%- endmacro %}


{#-
  rank_for_user — serving-layer ranked feed for ONE lens and ONE user location.

  Reads item_interestingness, joins the lens_config seed row for `lens_id`
  (fetched at COMPILE time via run_query so the eligibility_sql / sort_expr land
  inline), applies:
    * the lens eligibility filter,
    * a time window: occurred_at >= now - window_days for past lenses; for the
      forward-looking `soon` lens, scheduled_for <= now + window_days,
    * a per-request Haversine proximity boost vs (user_lat, user_lng) within
      civic_proximity_radius_m (proximity is the ONLY per-request signal and is
      deliberately absent from the static score),
  then orders by the lens's sort_expr (default feed -> interestingness_score).

  Invoke with literal args (it resolves the lens row at compile), e.g. from an
  analysis or a per-request dbt compile. user_lat/user_lng may be 'null' to skip
  the proximity boost (then proximity_meters is null and sorts last).
-#}
{% macro rank_for_user(lens_id, user_lat='null', user_lng='null', window_days=365, limit_n=100) %}
{%- set radius_m = var('civic_proximity_radius_m', 40000) -%}
{%- set lens_row = {'eligibility_sql': 'true', 'sort_expr': 'interestingness_score', 'direction': 'desc'} -%}
{%- if execute -%}
  {%- set q -%}
    select eligibility_sql, sort_expr, direction
    from {{ ref('lens_config') }}
    where lens_id = '{{ lens_id }}'
  {%- endset -%}
  {%- set res = run_query(q) -%}
  {%- if res and res.rows | length > 0 -%}
    {%- set lens_row = {'eligibility_sql': res.rows[0][0], 'sort_expr': res.rows[0][1], 'direction': res.rows[0][2]} -%}
  {%- endif -%}
{%- endif -%}

-- depends_on: {{ ref('lens_config') }}
-- depends_on: {{ ref('item_interestingness') }}
with feed as (
    select
        f.*,
        case
            when {{ user_lat }}::float is null or f.primary_latitude is null then null
            else 2 * 6371000 * asin(sqrt(
                power(sin(radians(f.primary_latitude - {{ user_lat }}::float) / 2), 2)
                + cos(radians({{ user_lat }}::float)) * cos(radians(f.primary_latitude))
                * power(sin(radians(f.primary_longitude - {{ user_lng }}::float) / 2), 2)
            ))
        end as proximity_meters
    from {{ ref('item_interestingness') }} f
),

eligible as (
    select
        *,
        -- proximity boost ∈ [0,1]: 1 at the user, 0 at/after the radius edge
        case
            when proximity_meters is null then 0.0
            else greatest(0.0, 1.0 - proximity_meters / {{ radius_m }}.0)
        end as proximity_boost
    from feed
    where ({{ lens_row['eligibility_sql'] }})
      {% if lens_id == 'soon' -%}
      and scheduled_for is not null
      and scheduled_for <= current_date + {{ window_days }}
      {%- else -%}
      and occurred_at >= current_date - {{ window_days }}
      {%- endif %}
)

select
    *,
    -- final per-request rank value: lens sort signal lifted by proximity.
    interestingness_score * (1 + proximity_boost) as feed_rank_value
from eligible
order by {{ lens_row['sort_expr'] }} {{ lens_row['direction'] }} nulls last,
         proximity_boost desc,
         interestingness_score desc
limit {{ limit_n }}
{% endmacro %}
