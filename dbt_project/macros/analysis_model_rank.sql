{#- #2699: the owner's model ranking (seed analysis_model_rank), 1 = best; unlisted models rank 1000.
    Pass a table-qualified column (x.ai_model): a bare name would bind to the seed's own column. -#}
{% macro analysis_model_rank_of(model_col) -%}
coalesce((select _amr.model_rank from {{ ref('analysis_model_rank') }} _amr where _amr.ai_model = {{ model_col }}), 1000)
{%- endmacro %}

{#-
  trim_to_best_model(): post_hook for the child event_* marts (#2699).
  Per meeting (analysis_id), keep only the rows of the best-ranked model the table holds and
  remove the rows of lower-ranked models. A meeting is never emptied: a model's rows go only when
  a better model's rows for the same meeting are present. Two unlisted models tie and both stay.
-#}
{% macro trim_to_best_model() -%}
with per_meeting as (
    select
        x.analysis_id,
        min({{ analysis_model_rank_of('x.source_ai_model') }}) as best_rank
    from {{ this }} x
    where x.analysis_id is not null
    group by x.analysis_id
    having count(distinct x.source_ai_model) > 1
)
delete from {{ this }} t
using per_meeting b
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
