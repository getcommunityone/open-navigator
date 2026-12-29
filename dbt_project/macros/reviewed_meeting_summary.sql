{#-
  apply_reviewed_meeting_summary(): post_hook for event_meeting (#5465).
  event_meeting is append-only, so a summary a person found wrong (seed reviewed_meeting_summary) is rewritten on the
  row. The md5 guard leaves the row alone once a later read has replaced the reviewed text. Runs after
  refresh_meeting_to_best_model().
-#}
{% macro apply_reviewed_meeting_summary() -%}
update {{ this }} m
set meeting_summary = r.corrected_summary
from {{ ref('reviewed_meeting_summary') }} r
where m.video_id = r.video_id
  and md5(m.meeting_summary) = r.wrong_summary_md5
{%- endmacro %}
