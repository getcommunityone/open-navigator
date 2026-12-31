{{ config(materialized='table', tags=['marts', 'open_data']) }}

/* Open data: checked decisions on data centers (#5964). Grain: one row per decision in data_center_decision that a
   person has checked against the government's own record. */
{{ local_action_index('data_center_decision', 'data_center_decision_id', 'data_centers', {'effective_date':'date','expiration_date':'date'}) }}
