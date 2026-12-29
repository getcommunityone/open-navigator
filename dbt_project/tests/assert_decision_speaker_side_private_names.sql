-- Anyone who isn't an official or staff speaking in their role is "First L.", with at most a group in brackets.
-- And a meeting's card leads with one item only.
select video_id, item_number, speaker_display as problem
from {{ ref('decision_speaker_side') }}
where speaker_no > 0
  and speaker_group not in ('official', 'staff')
  and speaker_display !~ '^\S+ [[:alpha:]]\.( \(.+\))?$'
union all
select video_id, null, 'more than one lead item'
from {{ ref('decision_speaker_side') }}
where is_lead
group by video_id
having count(distinct item_number) > 1
