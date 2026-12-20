{#- #2699: the owner's model ranking (seed analysis_model_rank), 1 = best; unlisted models rank 1000.
    Pass a table-qualified column (x.ai_model): a bare name would bind to the seed's own column. -#}
{% macro analysis_model_rank_of(model_col) -%}
coalesce((select _amr.model_rank from {{ ref('analysis_model_rank') }} _amr where _amr.ai_model = {{ model_col }}), 1000)
{%- endmacro %}

{#-
  trim_to_best_model(): post_hook for the child event_* marts (#2699, #4841).
  Per meeting video (coalesce(event_meeting.video_id, analysis_id::text)), keep only the rows
  of the best-ranked model the table holds and remove the rows of lower-ranked models. Grouping
  by video_id matches assert_one_decision_model_per_meeting_video even when a video holds more
  than one pre-#2691 event_meeting_id. A meeting is never emptied: a model's rows go only when
  a better model's rows for that meeting are present. Two unlisted models tie and both stay.
-#}
{% macro trim_to_best_model() -%}
with target_rows as (
    select
        x.analysis_id,
        coalesce(m.video_id, x.analysis_id::text) as meeting_key
    from {{ this }} x
    left join {{ ref('event_meeting') }} m on m.event_meeting_id = x.analysis_id
    where x.analysis_id is not null
    group by x.analysis_id, m.video_id
),
per_meeting as (
    select
        tr.meeting_key,
        min({{ analysis_model_rank_of('x.source_ai_model') }}) as best_rank
    from {{ this }} x
    join target_rows tr on tr.analysis_id = x.analysis_id
    group by tr.meeting_key
    having count(distinct x.source_ai_model) > 1
),
to_trim as (
    select
        tr.analysis_id,
        b.best_rank
    from target_rows tr
    join per_meeting b on b.meeting_key = tr.meeting_key
)
delete from {{ this }} t
using to_trim b
where t.analysis_id = b.analysis_id
  and {{ analysis_model_rank_of('t.source_ai_model') }} > b.best_rank
{%- endmacro %}

{#-
  refresh_meeting_to_best_model(): post_hook for event_meeting (#2699).
  A video keeps its event_meeting_id (#2691). When its preferred analysis (int_preferred_event_analysis,
  ranked by analysis_model_rank) comes from a better-ranked model than the one the row was built from,
  copy that analysis's summary fields onto the row. extracted_at stays: it is the incremental watermark.
-#}
{% macro refresh_meeting_to_best_model() -%}
update {{ this }} m
set meeting_summary = b.meeting_summary,
    agenda_summary  = b.agenda_summary,
    session_info    = b.session_info,
    body_name       = b.body_name,
    source_ai_model = b.source_ai_model
from (
    select distinct on (a.video_id)
        a.video_id,
        s.meeting_summary,
        s.agenda_summary,
        s.session_info,
        s.body_name,
        s.source_ai_model,
        {{ analysis_model_rank_of('s.source_ai_model') }} as model_rank
    from {{ ref('bronze_meetings_from_ai') }} s
    join {{ ref('int_preferred_event_analysis') }} p on p.analysis_id = s.source_event_id
    join {{ source('bronze', 'bronze_events_analysis_ai') }} a on a.id = s.source_event_id
    where a.video_id is not null
    order by a.video_id, s.extracted_at desc
) b
where m.video_id = b.video_id
  and b.model_rank < {{ analysis_model_rank_of('m.source_ai_model') }}
{%- endmacro %}
