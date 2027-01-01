{{ config(materialized='table', tags=['intermediate']) }}

/*
    intermediate.int_land_use_request (#6019): the decided zoning and land-use requests of the pilot places, and whether the record
    holds an objection to each. Grain: one row per request decided at a meeting.

      * Only event_decision rows with a zoning, land-use or historic-preservation theme, a request type and a final word of approved or
        denied. A tabled, continued or withdrawn request has no row, nor does a change to the zoning rules themselves.
      * Two rows of one meeting can share a headline ("Short-Term Rental Approved with Conditions") and be two
        properties, so both stay. The same headline for the same place on the same day is one request, kept once.
      * A council committee only looks at a request before the council votes that day, so committee rows are left out.
      * A planning commission's recommendation and the council's later vote are two decisions, so they are two rows.
      * objection_text is the reasoning against the request: the main view of a denied one, and the other views of an
        approved one. A view that only asks for more ("Approve with higher limits") is not an objection.
        It is the meeting analysis's own summary and can name people, so it stays here and is never published.

    Pilot places: var land_use_request_places. The argument rules have only been checked by hand for those.
*/

with decision as (
    select distinct on (event_decision_id)
        event_decision_id, analysis_id, place_refs, headline, decision_statement, outcome, competing_views
    from {{ ref('event_decision') }}
    where primary_theme ~* 'zoning|land use|historic preservation'
    order by event_decision_id, extracted_at desc
),

placed as (
    select
        d.event_decision_id,
        d.place_refs,
        coalesce(m.body_name, '') as meeting_name,
        g.jurisdiction_id,
        g.state_code,
        case
            when coalesce(m.meeting_date, m.event_date)::text ~ '^\d{4}-\d{2}-\d{2}'
                then left(coalesce(m.meeting_date, m.event_date)::text, 10)::date
        end as meeting_date,
        d.headline,
        d.competing_views,
        lower(concat_ws(' ', d.headline, d.decision_statement)) as request_text,
        case
            when lower(d.outcome) ~ '^(approved|adopted|granted)' then 'approved'
            when lower(d.outcome) ~ '^(denied|failed|rejected|did not)' then 'denied'
        end as outcome_code
    from decision as d
    inner join {{ ref('int_event_decision__jurisdiction') }} as g on g.event_decision_id = d.event_decision_id::text
    left join {{ ref('event_meeting') }} as m on m.event_meeting_id = d.analysis_id
    where g.jurisdiction_id in ('{{ var("land_use_request_places") | join("', '") }}')
      and coalesce(m.body_name, '') !~* '\ycommittee\y'
),

-- What was asked for, from the headline; the longer statement is read only when the headline doesn't say.
typed as (
    select p.*, coalesce(h.request_type, t.request_type) as request_type
    from placed as p
    {% for alias, text in [('h', 'lower(p.headline)'), ('t', 'p.request_text')] %}
    cross join lateral (
        select case
            when {{ text }} ~ 'short-term rental' then 'short_term_rental'
            when {{ text }} ~ 'rezon|zoning (change|for|amendment) |annex' then 'rezoning'
            when {{ text }} ~ 'subdivision .*(approved|denied)|\yplat\y|\ypud\y|planned unit development' then 'subdivision'
            when {{ text }} ~ 'varianc' then 'variance'
            when {{ text }} ~ 'special exception|conditional use' then 'special_exception'
            when {{ text }} ~ 'subdivi' then 'subdivision'
            when {{ text }} ~ 'certificate of appropriateness|historic' or p.meeting_name ~* 'historic preservation' then 'historic_district'
        end as request_type
    ) as {{ alias }}
    {% endfor %}
    where p.outcome_code is not null
      -- a change to the rules, or a pause on permits, is not a request
      and p.request_text !~ 'new (comprehensive )?zoning ordinance|text amendment|ordinance amendment|suspen(d|sion)'
),

one_each as (
    select distinct on (jurisdiction_id, meeting_date, lower(headline), place_refs::text) *
    from typed
    where request_type is not null and meeting_date is not null
    order by jurisdiction_id, meeting_date, lower(headline), place_refs::text, event_decision_id
),

objection as (
    select r.event_decision_id, string_agg(lower(concat_ws(' . ',
        v.view ->> 'view_label', v.view ->> 'problem_diagnosis', v.view ->> 'causal_story')), ' . ' order by v.n) as objection_text
    from one_each as r
    cross join lateral jsonb_array_elements(
        case
            when r.outcome_code = 'denied' then jsonb_build_array(r.competing_views -> 'dominant_view')
            when jsonb_typeof(r.competing_views -> 'counter_views') = 'array' then r.competing_views -> 'counter_views'
            else '[]'::jsonb
        end
    ) with ordinality as v(view, n)
    where jsonb_typeof(v.view) = 'object'
      and (r.outcome_code = 'denied' or coalesce(v.view ->> 'view_label', '') !~* '^(approve|support|adjust)\y|^applicant.s (justification|request|position)')
    group by r.event_decision_id
)

select
    r.event_decision_id::text                            as event_decision_id,
    r.jurisdiction_id::text                              as jurisdiction_id,
    r.state_code::text                                   as state_code,
    ({{ state_code_to_name('r.state_code') }})::text     as state,
    r.meeting_date::date                                 as meeting_date,
    r.headline::text                                     as headline,
    r.request_type::text                                 as request_type,
    r.outcome_code::text                                 as outcome_code,
    (nullif(btrim(o.objection_text, ' .'), '') is not null)::boolean as has_objection,
    nullif(btrim(o.objection_text, ' .'), '')::text      as objection_text
from one_each as r
left join objection as o on o.event_decision_id = r.event_decision_id
