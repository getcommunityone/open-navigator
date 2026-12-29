{{ config(materialized='view') }}

/*
    Which extracted places are private homes (#5560, owner 2026-12-28). One row per extraction with a numbered street
    address, from bronze and from the stored event_place rows (so an id can appear twice). A numbered address is a home unless the address or its decision names a business or public place and
    nothing says home. Words inside a street name ("Center Street", "Park Avenue") don't count.
    Read by the home masking (macros/mask_home_places.sql), ingestion.geocode.home_tracts and stg_places__address.
*/

{%- set suffix = '(street|st|avenue|ave|road|rd|drive|dr|lane|ln|court|ct|boulevard|blvd|way|highway|hwy|place|pl|circle|cir|parkway|pkwy|terrace|trail)' %}

{#- Stored rows are read too: their analysis ids were renumbered, so many match no bronze row. Literal names,
    because event_place's post-hook reads this view. #}
{%- set stored = adapter.get_relation(database=target.database, schema='gold', identifier='event_place') %}

with places as (
    select distinct on (source_event_id_place_id)
        md5(source_event_id_place_id) as event_place_id,
        source_event_id, place_id, raw_text, normalized_address, street_address, city, state_code, geocode_query,
        false as is_stored
    from {{ ref('bronze_places_from_ai') }}
    order by source_event_id_place_id, extracted_at desc
    {%- if stored %}
),

stored_places as (
    select
        event_place_id, analysis_id, place_id, raw_text, normalized_address, street_address,
        coalesce(nullif(btrim(place_city), ''), city), coalesce(nullif(btrim(place_state_code), ''), state_code),
        geocode_query, true as is_stored
    from gold.event_place
    {%- endif %}
),

every_place as (
    select * from places
    {%- if stored %}
    union all
    select * from stored_places
    {%- endif %}
),

numbered as (
    select *, concat_ws(' | ', street_address, normalized_address, raw_text, geocode_query) as address_text
    from every_place
    where street_address ~ '^\s*\d'
       or concat_ws(' | ', normalized_address, raw_text, geocode_query)
          ~* '\m\d{1,6}\s+(([nsew]|north|south|east|west)\.?\s+)?[a-z0-9.'' ]{2,30}\m{{ suffix }}\M'
),

said as (
    select n.event_place_id, string_agg(concat_ws(' ', d.headline, d.decision_statement), ' | ') as decisions
    from numbered as n
    join {{ ref('bronze_decisions_from_ai') }} as d
      on d.source_event_id = n.source_event_id
     and (d.primary_place_id = n.place_id or coalesce(d.place_refs, '[]'::jsonb) ? n.place_id)
    where not n.is_stored
    group by 1
    {%- if stored %}
    union all
    select n.event_place_id, string_agg(concat_ws(' ', d.headline, d.decision_statement), ' | ')
    from numbered as n
    join gold.event_decision as d
      on d.analysis_id = n.source_event_id
     and (d.primary_place_id = n.place_id or coalesce(d.place_refs, '[]'::jsonb) ? n.place_id)
    where n.is_stored
    group by 1
    {%- endif %}
),

words as (
    select
        n.*,
        regexp_replace(concat_ws(' | ', n.address_text, s.decisions),
                       '([a-z0-9]+\s+){1,2}{{ suffix }}\M', ' ', 'gi') as words
    from numbered as n
    left join (select event_place_id, string_agg(decisions, ' | ') as decisions from said group by 1) as s using (event_place_id)
)

select
    event_place_id,
    source_event_id,
    place_id,
    coalesce(nullif(btrim(street_address), ''), normalized_address, raw_text) as address,
    city,
    state_code,
    lower(regexp_replace(trim(coalesce(normalized_address, geocode_query, raw_text)), '\s+', ' ', 'g')) as geocode_key,
    not (
        words ~* '\m(llc|inc|corp|company|church|school|university|college|library|hospital|clinic|city hall|town hall|courthouse|station|park|center|centre|restaurant|cafe|bar|grill|tavern|brewery|liquor|store|shop|market|salon|hotel|motel|bank|warehouse|plant|facility|museum|theater|theatre|stadium|airport|cemetery|dealership|daycare)\M'
        and words !~* '\m(residence|residents? of|residential|home|homes|house|dwelling|single[- ]family|duplex|townho\w+|apartments?|accessory (structure|building)|carport|porch|garage|backyard|front yard|rear yard|side yard)\M'
    ) as is_home
from words
