-- #2987: a meeting Jev read in full (every chunk) and found no data center item leaves the maps (excluded_no_item),
-- unless it carries a served public reading. Returns the meetings that break this; the test passes with none.
select l.video_id
from {{ ref('data_center_meeting_lean') }} as l
inner join {{ ref('stg_jev__transcript_screen') }} as s
    on s.video_id = l.video_id and s.question_version = l.question_version
where l.dc_outcome = 'no_data_center_item'
  and s.chunks_screened >= s.chunk_count
  and not l.public_against
  and not l.officials_sided_against_public
  and not l.excluded_no_item
