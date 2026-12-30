{{ config(severity='warn', tags=['event-extraction']) }}
-- A place with none of its words means a reading used a name for them that macros/reading_place.sql doesn't know (#5675).
select event_place_id, analysis_id, place_id, source_ai_model, extracted_at
from {{ ref('event_place') }} as t
where {{ is_blank_place('t') }}
