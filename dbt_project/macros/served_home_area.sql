{#-
    How the public views show a private home (#5560): its random home_id, its Census tract, the name of its area and a point
    inside that area. The area is its block when 10 or more homes are in it, else its tract (#5636). The codes of its block and
    block group are never served. Its address, its slug and its own point stay in gold, where nothing is changed.
    Used by publish_public_serving in both modes (view and materialize).

    A model these views read is swapped for a new one when it is built, and the views on the old one go with it. Its post_hook,
    republish_home_views, points them at the new one before that happens, so the site never loses them.

    It fails safe. A place with a digit in it and no answer in event_place_home is not served, so an address nobody has
    checked is never shown, and neither is a home with no home_id or no area. An answer counts only for the extraction it
    was made for (extracted_at). When event_place_home or event_decision_home isn't built yet, every row is unanswered.

    New columns go at the end of a view: create or replace view can only add them there.
-#}

{#- The answers, or an empty stand-in with the same columns while the table isn't built. -#}
{% macro home_answers(name) -%}
{%- set built = run_query("select to_regclass('gold." ~ name ~ "') as r") if execute else none -%}
{%- if built and built.rows and built.rows[0][0] is not none -%}
gold.{{ name }}
{%- elif name == 'event_place_home' -%}
(select null::text as event_place_id, null::timestamp as extracted_at, null::integer as analysis_id, null::text as place_id,
        null::boolean as is_home, null::boolean as is_called_home, null::text as home_id, null::text as tract_geoid, null::text as area_name,
        null::double precision as latitude, null::double precision as longitude where false)
{%- else -%}
(select null::text as event_decision_id, null::timestamp as extracted_at, null::text as primary_place_id,
        null::boolean as primary_is_hidden, null::jsonb as place_refs, null::text as subject_id, null::jsonb as legislation_refs,
        null::jsonb as financial_item_refs, null::double precision as primary_latitude, null::double precision as primary_longitude
 where false)
{%- endif -%}
{%- endmacro %}


{% macro served_event_place_geocoded() -%}
select
    case when h.is_home then h.home_id || '_' || g.analysis_id else g.event_place_id end as event_place_id,
    case when h.is_home then h.home_id || '_' || g.analysis_id else g.extraction_key end as extraction_key,
    g.analysis_id, g.legacy_event_id, g.c1_event_id, g.state_code, g.state, g.jurisdiction_name, g.jurisdiction_type, g.city,
    case when h.is_home then h.home_id else g.place_id end as place_id,
    case when h.is_home then null else g.raw_text end as raw_text,
    case when h.is_home then null else g.normalized_address end as normalized_address,
    g.place_type,
    case when h.is_home then null else g.street_address end as street_address,
    g.place_city, g.place_state_code,
    case when h.is_home then null else g.geocode_query end as geocode_query,
    case when h.is_home then h.latitude else g.latitude end as latitude,
    case when h.is_home then h.longitude else g.longitude end as longitude,
    case when h.is_home then case when h.area_name like 'the Census block %' then 'census_block' else 'census_tract' end
         else g.geocode_source end as geocode_source,
    g.geocode_status, g.linked_decision_ids,
    case when h.is_home then null else g.linked_item_ids end as linked_item_ids,
    g.mention_count, g.source_ai_model, g.extracted_at,
    coalesce(h.is_home, false) as location_is_approximate,
    case when h.is_home then h.tract_geoid end as tract_geoid,
    case when h.is_home then h.area_name end as area_name
from gold.event_place_geocoded as g
left join {{ home_answers('event_place_home') }} as h
    on h.event_place_id = g.event_place_id and h.extracted_at = g.extracted_at
where g.latitude is not null
  and case when h.is_home then h.home_id is not null and h.latitude is not null
           when h.is_home is null
               then concat_ws(' ', g.place_id, g.raw_text, g.normalized_address, g.street_address, g.geocode_query) !~ '[0-9]'
           else true end
{%- endmacro %}


{#- The diagram_* columns are left out (#493); an explicit list, so a new gold column must be added here to be served. -#}
{% macro served_event_decision() -%}
{%- set answered = "h.event_decision_id is not null" -%}
select
    d.event_decision_id, d.extraction_key, d.analysis_id, d.legacy_event_id, d.c1_event_id, d.state_code, d.state,
    d.jurisdiction_name, d.jurisdiction_type, d.city, d.decision_id,
    case when {{ answered }} then h.subject_id when d.subject_id !~ '[0-9]' then d.subject_id end as subject_id,
    case when {{ answered }} then h.primary_place_id when d.primary_place_id !~ '[0-9]' then d.primary_place_id end as primary_place_id,
{%- for column in ['place_refs', 'legislation_refs', 'financial_item_refs'] %}
    case when {{ answered }} then h.{{ column }} when d.{{ column }}::text !~ '[0-9]' then d.{{ column }} end as {{ column }},
{%- endfor %}
    d.headline, d.decision_statement, d.primary_theme, d.outcome, d.vote_tally, d.human_element, d.competing_views,
    d.smart_brevity, d.source_ai_model, d.extracted_at, d.search_tsv
from gold.event_decision as d
left join {{ home_answers('event_decision_home') }} as h
    on h.event_decision_id = d.event_decision_id and h.extracted_at = d.extracted_at
{%- endmacro %}


{#- One row per decision and place. The place's answer is found through the decision's meeting: a slug repeats across meetings. -#}
{% macro served_event_decision_place() -%}
select
    case when h.is_home then md5(p.event_decision_id || '|' || h.home_id) else p.event_decision_place_id end as event_decision_place_id,
    p.event_decision_id,
    case when h.is_home then h.home_id else p.place_id end as place_id,
    p.is_primary
from gold.event_decision_place as p
left join lateral (
    select a.is_home, a.home_id
    from gold.event_decision as d
    join {{ home_answers('event_place_home') }} as a on a.analysis_id = d.analysis_id and a.place_id = p.place_id
    where d.event_decision_id = p.event_decision_id
    limit 1
) as h on true
where case when h.is_home then h.home_id is not null when h.is_home is null then p.place_id !~ '[0-9]' else true end
{%- endmacro %}


{% macro served_decision_place_label() -%}
select
    p.event_decision_id, p.state_code, p.jurisdiction_id,
    case when h.is_home then h.home_id else p.place_id end as place_id,
    p.place_type,
    case when h.is_home then case when h.is_called_home then 'A home' else 'An address' end || coalesce(' in ' || h.area_name, ' (not shown)')
         else p.place_label end as place_label,
    p.agreement_basis,
    case when h.is_home then case when p.latitude is not null then h.latitude end else p.latitude end as latitude,
    case when h.is_home then case when p.longitude is not null then h.longitude end else p.longitude end as longitude,
    coalesce(h.is_home, false) as location_is_approximate
from gold.decision_place_label as p
left join lateral (
    select a.is_home, a.is_called_home, a.home_id, a.area_name, a.latitude, a.longitude
    from gold.event_decision as d
    join {{ home_answers('event_place_home') }} as a on a.analysis_id = d.analysis_id and a.place_id = p.place_id
    where d.event_decision_id = p.event_decision_id
    limit 1
) as h on true
where case when h.is_home then h.home_id is not null
           when h.is_home is null then p.place_id || ' ' || p.place_label !~ '[0-9]'
           else true end
{%- endmacro %}


{#- subject_id and the two coordinates are empty: nothing reads them, and they hold a home's address and exact point. subject_key
    is the subject in words; money_flow.py groups by it, so a home's becomes its home_id. -#}
{% macro served_item_interestingness() -%}
select
    i.event_decision_id, i.meeting_id, i.jurisdiction_id, i.jurisdiction_source, i.jurisdiction_name, i.state_code, i.state,
    i.city, i.size_tier, i.occurred_at, i.scheduled_for,
    null::text as subject_id,
    case when coalesce(i.subject_id, '') !~ '[0-9]' then i.subject_key
         else coalesce(
             (select case when h.subject_id = i.subject_id then i.subject_key else h.subject_id end
              from {{ home_answers('event_decision_home') }} as h where h.event_decision_id = i.event_decision_id),
             i.event_decision_id)
    end as subject_key,
    i.title, i.summary, i.primary_theme, i.cofog_code, i.outcome, i.conflict, i.money, i.novelty, i.engagement, i.surprise,
    i.urgency, i.buried, i.votes_yes, i.votes_no, i.total_votes, i.competing_views_count, i.has_competing_views,
    i.public_comment_speaker_count, i.net_dollar_impact, i.appearance_idx, i.is_reversal, i.is_revisit,
    null::double precision as primary_latitude,
    null::double precision as primary_longitude,
    i.time_decay, i.interestingness_score, i.top_signals
from gold.item_interestingness as i
{%- endmacro %}


{#- The decisions whose hidden addresses may all be homes, the area when it is known, and whether the record says "home". -#}
{% macro served_event_decision_home() -%}
select event_decision_id, state_code, tract_geoid, area_name, is_called_home
from gold.event_decision_home
where names_only_homes
{%- endmacro %}


{#- A post_hook, in the build's own transaction: each public view named here is written again, so it reads the table just built.
    Only a view that is there is written, and only in the mode where public holds views of gold. When one can't be written,
    nothing is lost: publish_public_serving makes it again at the end of the run, as it did before this hook. -#}
{% macro republish_home_views(names) -%}
{%- if execute and var('public_serving_mode', 'view') == 'view' and not var('public_serving_launch_scope', false) -%}
{%- set bodies = {
    'event_place_geocoded': served_event_place_geocoded(),
    'event_decision_place': served_event_decision_place(),
    'decision_place_label': served_decision_place_label(),
    'event_decision': served_event_decision(),
    'item_interestingness': served_item_interestingness(),
    'event_decision_home': served_event_decision_home(),
} -%}
{%- set there = run_query("select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relkind = 'v'") -%}
{%- set views = there.rows | map(attribute=0) | list -%}
{%- for name in names if name in views %}
do $republish$
begin
    execute 'create or replace view public.{{ name }} as ' || $body${{ bodies[name] }}$body$;
exception when others then
    raise notice 'republish_home_views: public.{{ name }} is left for the end of the run (%)', sqlerrm;
end
$republish$;
{%- endfor %}
{%- endif -%}
{%- endmacro %}
