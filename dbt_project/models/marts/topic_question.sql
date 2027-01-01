/*
    public.topic_question — the sub-questions the Claude meeting read (Pass 2, #3042) asks for each Tier 1 topic, the
    list a topic map's Question menu shows (#3077). Grain: one row per (topic_id, proposition_slug).

    From the pass2_question seed (generated from llm.gemini.audio_extract.tier1_subquestions(), never edited by hand).
    The topic is the one the question is ASKED under, not its slug's prefix: local-taxation.abatement belongs to Jobs and
    workforce, water-fluoridation.p1-fluoridate to Access to health care. topic_place_reading files each side under this
    topic, so a topic's "all questions" row counts every question in this list.

    PK : (topic_id, proposition_slug); proposition_slug is also unique on its own
    FK : topic_id -> civicsearch_topic

    problem_statement (#3595) is the topic's own problem statement from the curated_topics seed (step 1 of a frame,
    web_docs/docs/development/frame-analysis.md): the same on every question of the topic, null where none is written.
*/

select
    t.topic_id::integer                 as topic_id,
    q.topic_query_id::text              as topic_slug,
    q.proposition_slug::text            as proposition_slug,
    q.label::text                       as label,
    q.display_order::integer            as display_order,
    q.for_label::text                   as for_label,
    q.against_label::text               as against_label,
    nullif(trim(c.problem_statement), '')::text as problem_statement,
    (case
        when q.proposition_slug in (
            'data-centers.p1-approve-project',
            'data-centers.p2-siting',
            'short-term-rentals.p1-permit',
            'homelessness-and-shelters.p5-site',
            'access-to-health-care.treatment-siting',
            'local-taxation.abatement',
            'jobs-and-workforce.q-project-site',
            'traffic-safety.q-street-change',
            'traffic-safety.q-dangerous-road'
        ) then 'decision'
        else 'general'
    end)::text                          as question_kind
from {{ ref('pass2_question') }} as q
join {{ ref('civicsearch_topic') }} as t
    on t.query_id = q.topic_query_id and t.source = 'curated'
left join {{ ref('curated_topics') }} as c
    on c.query_id = q.topic_query_id
