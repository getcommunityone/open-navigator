{{ config(materialized='table', tags=['marts', 'open_data']) }}

/* Decisions on public health: fluoridation, health boards, ambulances, hospitals and clinics (#5964).
   Grain: one row per decision. */
{{ topic_decision('health_decision_id',
   '\\y(fluorid(e|ation)|board of health|health (board|order|department|district)|ambulances?|ems|emergency medical services?|hospitals?|(health|medical|dental) (clinic|center)s?|clinics?)\\y') }}
