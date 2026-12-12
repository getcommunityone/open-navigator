/*
    public.topic_question — the sub-questions the Claude meeting read (Pass 2, #3042) asks for each Tier 1 topic, the
    list a topic map's Question menu shows (#3077). Grain: one row per (topic_id, proposition_slug).

    From the pass2_question seed (generated from llm.gemini.audio_extract.tier1_subquestions(), never edited by hand).
    The topic is the one the question is ASKED under, not its slug's prefix: local-taxation.abatement belongs to Jobs and
    workforce, water-fluoridation.p1-fluoridate to Access to health care. topic_place_reading files each side under this
    topic, so a topic's "all questions" row counts every question in this list.

    PK : (topic_id, proposition_slug); proposition_slug is also unique on its own
    FK : topic_id -> civicsearch_topic
*/

select
    t.topic_id::integer                 as topic_id,
    q.topic_query_id::text              as topic_slug,
    q.proposition_slug::text            as proposition_slug,
    q.label::text                       as label,
    q.display_order::integer            as display_order,
    q.for_label::text                   as for_label,
    q.against_label::text               as against_label
from {{ ref('pass2_question') }} as q
join {{ ref('civicsearch_topic') }} as t
    on t.query_id = q.topic_query_id and t.source = 'curated'
