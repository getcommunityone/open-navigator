/*
    public.topic_question_reason — the reasons a resident can give for or against a topic question (#3566). Grain: one row
    per (proposition_slug, side, reason_slug). From the question_reason seed, edited by hand: the closed list the side-reason
    classifier (python -m llm.claude.side_reasons) tags a public side with, and the words every state shows. A retired
    reason stays (retired_on set) so older tags keep a valid key; is_active says which rows the classifier may use.

    PK : reason_id = <proposition_slug>:<side>:<reason_slug>
    FK : proposition_slug -> topic_question (unique there); family_slug -> reason_family; replaced_by_id -> topic_question_reason
         (the self key is added by the post_hook: dbt can't declare it without a cycle)
    Docs: web_docs/docs/development/side-reasons.md
*/

{{ config(post_hook=["alter table {{ this }} add foreign key (replaced_by_id) references {{ this }} (reason_id)"]) }}

select
    r.reason_id::text                     as reason_id,
    r.proposition_slug::text              as proposition_slug,
    r.side::text                          as side,
    r.reason_slug::text                   as reason_slug,
    r.label::text                         as label,
    r.family_slug::text                   as family_slug,
    f.label::text                         as family_label,
    r.include_rule::text                  as include_rule,
    nullif(trim(r.exclude_rule), '')::text as exclude_rule,
    nullif(trim(r.example_quote), '')::text as example_quote,
    r.display_order::integer              as display_order,
    r.list_version::integer               as list_version,
    r.added_on::date                      as added_on,
    r.retired_on::date                    as retired_on,
    nullif(trim(r.replaced_by_id), '')::text as replaced_by_id,
    (r.retired_on is null)::boolean       as is_active
from {{ ref('question_reason') }} as r
join {{ ref('reason_family') }} as f on f.family_slug = r.family_slug
where r.proposition_slug in (select proposition_slug from {{ ref('topic_question') }})
