/*
    Cost per model call (#2072). Grain: one row per stg_llm__call row (llm_call_id).
    Admin data: gold only, never published to public.

    Prices a call the way llm.usage.prices.call_cost_usd does (a pytest compares the two):
      * the price is the longest llm_model_price.model_key the model name starts with, chosen
        before the api_mode, so a model with no rate for its mode is unpriced, not repriced;
      * a call after valid_until (UTC day) is unpriced;
      * a model priced by time of day uses its peak rate inside an llm_price_peak_window
        (UTC weekday, start <= time < end) and its off_peak rate outside one;
      * a call in an audio stage (prices.AUDIO_STAGES) uses the model's audio input rate when it has one (#4088);
      * cost = (uncached input x input + cached x cached rate + (output + thinking) x output) / 1M.
    cost_usd is null when no price applies, input or output tokens are null, or cached tokens
    were used and the price has no cached rate. Never guessed.

    paid_with (#4088): free_tier on a free-tier key, else what llm_payment_source records for the provider on that
    UTC day (credit or paid), else null. Null means nobody has confirmed how it was paid.
*/

with calls as (
    select
        *,
        coalesce(api_mode, 'interactive')                        as price_mode,
        cast(called_at at time zone 'UTC' as date)               as call_date,
        cast(called_at at time zone 'UTC' as time)               as call_time,
        extract(isodow from called_at at time zone 'UTC')::int   as call_weekday
    from {{ ref('stg_llm__call') }}
),

keyed as (
    select
        c.*,
        (
            select k.model_key
            from (select distinct model_key from {{ ref('llm_model_price') }}) k
            where starts_with(coalesce(c.model, ''), k.model_key)
            order by length(k.model_key) desc
            limit 1
        ) as price_model_key
    from calls c
),

windowed as (
    select
        k.*,
        exists (
            select 1
            from {{ ref('llm_price_peak_window') }} w
            where w.model_key = k.price_model_key
              and w.weekday = k.call_weekday
              and k.call_time >= w.start_utc
              and k.call_time < w.end_utc
        ) as in_peak,
        exists (
            select 1
            from {{ ref('llm_model_price') }} t
            where t.model_key = k.price_model_key
              and t.api_mode = k.price_mode
              and t.rate_window <> 'all'
        ) as timed
    from keyed k
),

priced as (
    select
        w.*,
        p.rate_window,
        case
            when w.stage in ('audio_extract', 'audio_transcribe')
                then coalesce(p.audio_input_usd_per_1m, p.input_usd_per_1m)
            else p.input_usd_per_1m
        end as input_usd_per_1m,
        p.cached_input_usd_per_1m,
        p.output_usd_per_1m,
        p.read_date as price_read_date
    from windowed w
    left join {{ ref('llm_model_price') }} p
        on p.model_key = w.price_model_key
       and p.api_mode = w.price_mode
       and (p.valid_until is null or w.call_date <= p.valid_until)
       and p.rate_window = case
            when not w.timed then 'all'
            when w.in_peak then 'peak'
            else 'off_peak'
        end
),

computed as (
    select
        p.*,
        cast(
            case
                when p.rate_window is null
                  or p.input_token_count is null
                  or p.output_token_count is null then null
                when coalesce(p.cached_input_token_count, 0) > 0 and p.cached_input_usd_per_1m is null then null
                else (
                    greatest(p.input_token_count - coalesce(p.cached_input_token_count, 0), 0) * p.input_usd_per_1m
                    + coalesce(p.cached_input_token_count, 0) * coalesce(p.cached_input_usd_per_1m, 0)
                    + (p.output_token_count + coalesce(p.thinking_token_count, 0)) * p.output_usd_per_1m
                ) / 1000000.0
            end as numeric(12, 6)
        ) as seed_cost_usd
    from priced p
)

select
    c.llm_call_id,
    called_at,
    c.provider,
    model,
    api_mode,
    stage,
    video_id,
    jurisdiction_id,
    run_id,
    input_token_count,
    cached_input_token_count,
    output_token_count,
    thinking_token_count,
    total_token_count,
    latency_seconds,
    attempt_count,
    is_ok,
    error_type,
    host_name,
    api_key_name,
    api_key_tier,
    case when rate_window is not null then price_model_key end   as price_model_key,
    rate_window,
    price_read_date,
    seed_cost_usd                                                as cost_usd,
    cast(coalesce(list_usd, seed_cost_usd) as numeric(12, 6))    as list_usd,
    cast(
        coalesce(
            billed_usd,
            case
                when lower(trim(coalesce(api_key_tier, ''))) = 'free' then cast(0 as numeric(12, 6))
                else seed_cost_usd
            end
        ) as numeric(12, 6)
    )                                                            as billed_usd,
    case
        when lower(trim(coalesce(api_key_tier, ''))) = 'free' then 'free_tier'
        else s.paid_with
    end                                                          as paid_with
from computed c
left join {{ ref('llm_payment_source') }} s
    on s.provider = c.provider
   and c.call_date >= s.from_date
   and (s.to_date is null or c.call_date <= s.to_date)
