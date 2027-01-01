{{ config(materialized='table') }}

/*
    public.land_use_request_argument (#6019): the arguments the record holds against each land-use request.
    Grain: one row per request and argument. Code only, no model: an argument counts when its pattern (seed
    request_argument) is found in int_land_use_request.objection_text. A request can have several arguments, or none that
    the list names.
*/

select
    r.event_decision_id::text as event_decision_id,
    a.argument_slug::text     as argument_slug,
    a.label::text             as label,
    a.display_order::integer  as display_order
-- depends_on: {{ ref('land_use_request') }} (its foreign key)
from {{ ref('int_land_use_request') }} as r
inner join {{ ref('request_argument') }} as a on r.objection_text ~* a.pattern
