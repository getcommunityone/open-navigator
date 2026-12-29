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
    {% do run_query(mask_home_places()) %}
    {% do run_query(mask_home_decision_refs()) %}
    {% do run_query("commit") %}
    {{ log("home addresses blanked in event_place and event_decision; nothing removed from bronze", info=True) }}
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
