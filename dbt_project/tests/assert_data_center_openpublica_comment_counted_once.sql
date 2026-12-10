-- #2980: an Open Publica comment never comes from a meeting we also count from YouTube (data_center_comment or a
-- YouTube data center passage). Returns the offending rows; none is a pass.
select o.data_center_openpublica_comment_id
from {{ ref('data_center_openpublica_comment') }} as o
inner join {{ ref('meeting_openpublica') }} as mo on mo.meeting_id = o.meeting_id
where mo.video_id in (select video_id from {{ ref('data_center_comment') }})
   or mo.video_id in (select video_id from {{ ref('int_data_center_transcript__passage') }})
