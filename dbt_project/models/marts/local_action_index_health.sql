{{ config(materialized='table', tags=['marts', 'open_data']) }}

/* Open data: checked decisions on public health (#5964). Grain: one row per decision in health_decision that a
   person has checked against the government's own record. */
{{ local_action_index('health_decision', 'health_decision_id', 'public_health', {'health_topic':'text','amount_usd':'numeric(14,2)'}) }}
