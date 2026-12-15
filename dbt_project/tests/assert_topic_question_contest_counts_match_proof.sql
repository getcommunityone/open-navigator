-- #3401: every contest row is backed by its meetings: meetings equals the number of video ids listed, residents_divided
-- has no items, the other signals have at least one, and a state row's area is its state code.
select proposition_slug, area_level, area_id, signal
from {{ ref('topic_question_contest') }}
where meetings < 1
   or meetings <> cardinality(video_ids)
   or (signal = 'residents_divided' and items <> 0)
   or (signal <> 'residents_divided' and items < 1)
   or (area_level = 'state' and area_id <> state_code)
