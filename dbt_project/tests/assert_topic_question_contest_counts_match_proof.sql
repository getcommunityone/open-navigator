-- #3401: every contest row is backed by its meetings: meetings equals the number of video ids listed, a jurisdiction
-- row's state is the state row's (and never larger than it), and residents_divided has no items.
select proposition_slug, area_level, area_id, signal
from {{ ref('topic_question_contest') }}
where meetings < 1
   or meetings <> cardinality(video_ids)
   or (signal = 'residents_divided' and items <> 0)
   or (signal <> 'residents_divided' and items < 1)
   or (area_level = 'state' and area_id <> state_code)
union all
select j.proposition_slug, j.area_level, j.area_id, j.signal
from {{ ref('topic_question_contest') }} as j
left join {{ ref('topic_question_contest') }} as s
    on s.proposition_slug = j.proposition_slug and s.signal = j.signal
    and s.area_level = 'state' and s.area_id = j.state_code
where j.area_level = 'jurisdiction' and j.state_code is not null
  and (s.area_id is null or j.meetings > s.meetings)
