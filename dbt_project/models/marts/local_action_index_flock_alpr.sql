{{ config(materialized='table', tags=['marts', 'open_data']) }}

/* Open data: checked decisions on license plate readers and other public cameras (#5964). Grain: one row per decision in alpr_decision that a
   person has checked against the government's own record. */
{{ local_action_index('alpr_decision', 'alpr_decision_id', 'license_plate_readers', {'technology_tag':'text','vendor_tag':'text','camera_count':'integer','contract_amount_usd':'numeric(14,2)'}) }}

-- After its sister table: each links to the same places and bodies, and three at once can block each other.
-- depends_on: {{ ref('local_action_index_data_centers') }}
