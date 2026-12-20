-- #4841: bronze.bronze_events_analysis_ai_id_seq must stay at or above every analysis id
-- referenced by append-only gold.event_* marts so reloads never reuse an old extraction_key
-- prefix for a different meeting.
with seq as (
    select
        coalesce(s.last_value, s.start_value - 1) as last_value
    from pg_sequences s
    where s.schemaname = 'bronze'
      and s.sequencename = 'bronze_events_analysis_ai_id_seq'
),
refs as (
    select
        'bronze.bronze_events_analysis_ai' as table_name,
        coalesce(max(id)::bigint, 0) as max_ref_id
    from {{ source('bronze', 'bronze_events_analysis_ai') }}
    union all
    select
        'gold.event_meeting' as table_name,
        coalesce(max(event_meeting_id)::bigint, 0) as max_ref_id
    from {{ ref('event_meeting') }}
    {% for mart in ['event_decision', 'event_financial_item', 'event_bill', 'event_person', 'event_place', 'event_topic'] %}
    union all
    select
        'gold.{{ mart }}' as table_name,
        coalesce(max(greatest(
            analysis_id::bigint,
            case
                when split_part(extraction_key, '_', 1) ~ '^[0-9]{1,18}$'
                then split_part(extraction_key, '_', 1)::bigint
                else 0
            end
        )), 0) as max_ref_id
    from {{ ref(mart) }}
    {% endfor %}
)
select
    r.table_name,
    r.max_ref_id,
    s.last_value as seq_last_value
from refs r
cross join seq s
where s.last_value < r.max_ref_id
