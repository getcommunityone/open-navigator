{{
  config(
    materialized='view',
    tags=['intermediate', 'ai-extraction']
  )
}}

/*
One preferred analysis row per meeting video (#519).

bronze_events_analysis_ai is keyed on (event_id, analysis_type, ai_model), so a
Gemma load for a video that already has Gemini adds a second analysis. Downstream
marts (event_meeting, event_decision, …) would otherwise surface two decision
sets for the same meeting.

Selection rule (documented in
web_docs/docs/development/analysis-model-preference.md):
  1. The owner's model ranking in seed analysis_model_rank (#2699; it replaced the
     Gemini > Gemma > other pattern of #519). Unlisted models rank last.
  2. Tie-break: newest created_at, then highest analysis id
*/

select
    analysis_id,
    legacy_event_id,
    source_ai_model,
    created_at
from (
    select
        id as analysis_id,
        event_id as legacy_event_id,
        ai_model as source_ai_model,
        created_at,
        row_number() over (
            partition by event_id
            order by
                -- Owner's ranking, seed analysis_model_rank (#2699); unlisted models last.
                {{ analysis_model_rank_of('b.ai_model') }},
                created_at desc nulls last,
                id desc
        ) as _rn
    from {{ source('bronze', 'bronze_events_analysis_ai') }} b
    where structured_analysis is not null
      and {{ is_publishable_governance_analysis('structured_analysis') }}
) ranked
where _rn = 1
