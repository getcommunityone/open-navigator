{{ config(materialized='table') }}

-- public.land_use_request (#6019): one row per decided zoning or land-use request of the pilot places. The rules are in
-- int_land_use_request, which also keeps the reasoning text; that text can name people, so it is not published here.

select event_decision_id, jurisdiction_id, state_code, state, meeting_date, headline, request_type, outcome_code, has_objection
from {{ ref('int_land_use_request') }}
