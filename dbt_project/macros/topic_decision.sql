{#
    The decisions local meetings took on one subject, contested or not, in the shape of data_center_decision (#5964).
    `terms` is a case-insensitive regex the item's headline must match: a statement alone can mention a subject in
    passing (#945). These are leads for a person to check, not yet a published record.
#}
{% macro is_topic_decision(alias, terms) -%}
{{ alias }}.headline ~* '{{ terms }}'
    and coalesce({{ alias }}.outcome, '') !~* '^\s*(noted|discussion( only)?|discussed|public comments?|no action( taken)?)\s*[.]?\s*$'
{%- endmacro %}

{% macro topic_decision(id_column, terms) %}
with preferred as (
    select distinct k.event_meeting_id
    from {{ ref('int_preferred_event_analysis') }} as p
    inner join {{ ref('int_event_meeting_key') }} as k on k.analysis_source_id = p.analysis_id
),

meetings as (
    select distinct on (event_meeting_id)
        event_meeting_id, video_id, meeting_date, event_date, jurisdiction_name, state_code, state
    from {{ ref('event_meeting') }}
    order by event_meeting_id, extracted_at desc
),

contested as (
    select
        d.event_decision_id as decision_key, d.analysis_id as event_meeting_id, true as contested,
        d.decision_id as item_id, d.headline, d.outcome
    from (
        select distinct on (event_decision_id) event_decision_id, analysis_id, decision_id, headline, outcome
        from {{ ref('event_decision') }}
        order by event_decision_id, extracted_at desc
    ) as d
    inner join preferred as p on p.event_meeting_id = d.analysis_id
    -- before the two lists are compared, so a debated row that was only talk can't hide the item that was approved
    where {{ is_topic_decision('d', terms) }}
),

uncontested as (
    select
        u.event_uncontested_item_id as decision_key, u.event_meeting_id, false as contested,
        u.item_id, u.headline, u.outcome
    from {{ ref('event_uncontested_item') }} as u
    where {{ is_topic_decision('u', terms) }}
      -- the analysis can list one action both ways; the debated row wins (same test as data_center_decision)
      and not exists (
          select 1 from contested as c
          where c.event_meeting_id = u.event_meeting_id
            and greatest(
                word_similarity(coalesce(u.headline, ''), coalesce(c.headline, '') || ' ' || coalesce(c.outcome, '')),
                word_similarity(coalesce(c.headline, ''), coalesce(u.headline, '') || ' ' || coalesce(u.outcome, ''))
            ) >= 0.4
      )
)

select
    d.decision_key::text                                        as {{ id_column }},
    d.event_meeting_id::integer                                 as event_meeting_id,
    d.contested::boolean                                        as contested,
    d.item_id::text                                             as item_id,
    d.headline::text                                            as headline,
    d.outcome::text                                             as outcome,
    -- a date later than today is a wrong source date (#472)
    (case when x.meeting_day <= current_date then x.meeting_day end)::date as meeting_date,
    m.jurisdiction_name::text                                   as jurisdiction_name,
    m.state_code::text                                          as state_code,
    m.state::text                                               as state,
    m.video_id::text                                            as video_id
from (select * from contested union all select * from uncontested) as d
inner join meetings as m on m.event_meeting_id = d.event_meeting_id
cross join lateral (
    select coalesce(
        case when m.meeting_date ~ '^\d{4}-\d{2}-\d{2}$' then m.meeting_date::date end,
        case when m.event_date ~ '^\d{4}-\d{2}-\d{2}$' then m.event_date::date end
    ) as meeting_day
) as x
{% endmacro %}
