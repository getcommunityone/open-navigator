{#-
    Private homes keep only a census block group and tract (#5560). Run as post-hooks of event_place and event_decision,
    so rows from earlier builds and new ones are both masked, whichever model builds last. bronze keeps the source
    records whole. A home's place_id is the address written as a slug, so it becomes 'home_' + a hash, in the decisions'
    refs too.

    The first removal from stored rows is one command, run by a person after ingestion.geocode.home_tracts:
        dbt run-operation mask_home_addresses
-#}

{% macro mask_home_addresses() %}
    {% set waiting = run_query(
        "select count(*) from " ~ ref('stg_places__home_address') ~ " as h where h.is_home and not exists ("
        ~ "select 1 from bronze.place_home_tract as t where t.event_place_id = h.event_place_id "
        ~ "and (t.tract_geoid is null or t.block_group_geoid is not null))") %}
    {% if waiting.columns[0].values()[0] > 0 %}
        {{ exceptions.raise_compiler_error("Homes not looked up yet. Run: python -m ingestion.geocode.home_tracts") }}
    {% endif %}
    {#- bronze keeps the addresses: stored rows whose analysis ids were renumbered have no source row there #}
    {% do run_query(save_home_places_to_bronze()) %}
    {#- the cache next: a stored row's cache key is gone once the row is masked #}
    {% do run_query(clear_home_geocode_cache()) %}
    {% do run_query(mask_home_places()) %}
    {% do run_query(mask_home_decision_refs()) %}
    {% do run_query("commit") %}
    {{ log("home addresses removed from event_place, event_decision and the geocode cache", info=True) }}
{% endmacro %}


{% macro save_home_places_to_bronze() %}
create table if not exists bronze.place_home_address as
    select event_place_id, extraction_key, place_id, raw_text, normalized_address, street_address, geocode_query,
           latitude, longitude, now() as saved_at
    from gold.event_place with no data;
insert into bronze.place_home_address
select p.event_place_id, p.extraction_key, p.place_id, p.raw_text, p.normalized_address, p.street_address,
       p.geocode_query, p.latitude, p.longitude, now()
from gold.event_place as p
where p.place_id !~ '^home_[0-9a-f]{12}$'
  and exists (select 1 from {{ ref('stg_places__home_address') }} as h where h.is_home and h.event_place_id = p.event_place_id)
  and not exists (select 1 from bronze.place_home_address as s where s.extraction_key = p.extraction_key)
{% endmacro %}


{% macro clear_home_geocode_cache() %}
with keys as materialized (
    select geocode_key, bool_and(is_home) as only_homes
    from {{ ref('stg_places__home_address') }} where geocode_key is not null group by 1
)
delete from bronze.place_geocode_cache as c using keys as k where k.geocode_key = c.geocode_key and k.only_homes
{% endmacro %}

{% macro mask_home_places() %}
update gold.event_place as p set
    raw_text = null,
    normalized_address = null,
    street_address = null,
    geocode_query = null,
    latitude = null,
    longitude = null,
    place_id = 'home_' || left(md5(p.place_id), 12),
    extraction_key = split_part(p.extraction_key, '_', 1) || '_home_' || left(md5(p.place_id), 12)
from {{ ref('stg_places__home_address') }} as h
where h.is_home and h.event_place_id = p.event_place_id and p.place_id !~ '^home_[0-9a-f]{12}$'
{% endmacro %}


{% macro mask_home_decision_refs() %}
with m as (
    select distinct analysis_id, place_id as masked from gold.event_place where place_id ~ '^home_[0-9a-f]{12}$'
),
refs as (
    update gold.event_decision as d set place_refs = x.refs
    from (
        select d2.event_decision_id, d2.extracted_at,
               jsonb_agg(coalesce(m.masked, r.ref) order by r.ord) as refs
        from gold.event_decision as d2
        cross join lateral jsonb_array_elements_text(
            case when jsonb_typeof(d2.place_refs) = 'array' then d2.place_refs else '[]'::jsonb end
        ) with ordinality as r(ref, ord)
        left join m on m.analysis_id = d2.analysis_id and m.masked = 'home_' || left(md5(r.ref), 12)
        group by 1, 2
        having count(m.masked) > 0
    ) as x
    where d.event_decision_id = x.event_decision_id and d.extracted_at = x.extracted_at
)
update gold.event_decision as d set primary_place_id = m.masked
from m
where m.analysis_id = d.analysis_id and m.masked = 'home_' || left(md5(d.primary_place_id), 12)
{% endmacro %}
