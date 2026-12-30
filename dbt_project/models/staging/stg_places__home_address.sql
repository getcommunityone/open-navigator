{{ config(materialized='view') }}

/*
    Which extracted places are private homes (#5560, owner 2026-12-28). One row per extraction with a numbered street
    address, from bronze and from the stored event_place rows (so an id can appear twice). A numbered address is a home
    unless the address or its decision names a business or public place and nothing says home.

    - A house number is needed. "10th Avenue", "Highway 31", "100 block of" and "54 feet west of" have none.
    - A road or junction (corridor, intersection, street, bridge) is a home's address only when its text also holds a
      house number followed by a named street.
    - A facility with a name of its own ("Oak Hall, 12 Main St"), or a public body's building, is a public place.
    - Places of worship count the same way for every faith.
    - Words inside a street name ("Center Street", "Park Avenue") and the place's own city ("Menlo Park") don't count.
    Read by the home masking (macros/mask_home_places.sql), ingestion.geocode.home_tracts and stg_places__address.
*/

{%- set suffix = '(street|st|avenue|ave|road|rd|drive|dr|lane|ln|court|ct|boulevard|blvd|way|highway|hwy|place|pl|circle|cir|parkway|pkwy|terrace|trail)' %}
{#- a house number: not an ordinal ("10th"), a count, a block or a county road ("200 North"). "212 10th Avenue" and "12 and 14 Oak St" have one, and
    so do the lettered numbers of some counties ("W123N4567"). #}
{%- set number = "([nsew]\\d{2,5})?[nsew]?\\d{1,6}[a-z]?" %}
{%- set house_number = number ~ "(\\s*(-|/|&|,|and|to)\\s*" ~ number ~ ")*\\s+(?!(and|at|to|block|blk|feet|ft|miles?|mi|acres?)\\M|(north|south|east|west|[nsew])\\.?\\s*([,|]|$))" %}
{#- a road's own number, removed before looking for a house number in running text #}
{%- set road_number = "\\m(highway|hwy|road|route|rte|rt|sr|cr|us|i|interstate|exit)[ .-]*\\d+[a-z]?\\M" %}
{%- set road_types = "('corridor', 'intersection', 'street', 'bridge', 'road', 'highway')" %}
{%- set named_types = "('facility', 'campus', 'school', 'park', 'government_agency', 'infrastructure')" %}

{#- Stored rows are read too: their analysis ids were renumbered, so many match no bronze row. Literal names,
    because event_place's post-hook reads this view. #}
{%- set stored = adapter.get_relation(database=target.database, schema='gold', identifier='event_place') %}

with places as (
    select distinct on (source_event_id_place_id)
        md5(source_event_id_place_id) as event_place_id,
        source_event_id, place_id, place_type, raw_text, normalized_address, street_address, city, state_code,
        geocode_query, false as is_stored
    from {{ ref('bronze_places_from_ai') }}
    order by source_event_id_place_id, extracted_at desc
    {%- if stored %}
),

stored_places as (
    select
        event_place_id, analysis_id, place_id, place_type, raw_text, normalized_address, street_address,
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
    where (
            coalesce(place_type, '') not in {{ road_types }}
        and street_address ~* '^\s*#?([nsew]\.?\s+)?{{ house_number }}\S'
    )
       or (
            place_type = 'street_address'
        and (normalized_address ~* '^\s*#?([nsew]\.?\s+)?{{ house_number }}\S' or raw_text ~* '^\s*#?([nsew]\.?\s+)?{{ house_number }}\S')
    )
       or (concat_ws(' | ', street_address, normalized_address, raw_text, geocode_query) ~ '\d'
           and regexp_replace(concat_ws(' | ', street_address, normalized_address, raw_text, geocode_query),
                              '{{ road_number }}', ' ', 'gi')
               ~* '\m{{ house_number }}[a-z0-9.'' ]{2,40}\m{{ suffix }}\M')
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
        -- the city's name goes first ("Gold Bar" is not a bar), then the street names
        regexp_replace(
            replace(lower(concat_ws(' | ', n.address_text, s.decisions)),
                    coalesce(nullif(lower(btrim(n.city)), ''), '|'), ' '),
            '([a-z0-9]+\s+){1,2}{{ suffix }}\M', ' ', 'g') as words,
        -- the reading calls it a facility and gives it a name, not only an address or a part of someone's property
        (
            coalesce(n.place_type, '') in {{ named_types }}
            and btrim(n.raw_text) ~* '^[a-z]{2}'
            and n.raw_text !~* '\m(barn|shed|leach\w*|septic|driveway|our|my|his|her|their)\M'
        )
        or n.address_text ~* '\m(city|town|village|county|municipal|government|public|police|fire|sheriff\S*|civic|community)\s+(safety\s+)?(hall|building|department|dept|offices?|annex|complex|headquarters)\M'
            as is_named_public_place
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
        (
            is_named_public_place
            or words ~* '\m(llc|inc|corp|company|church|mosque|masjid|synagogue|temple|chapel|cathedral|gurdwara|mandir|worship|school|university|college|library|hospital|clinic|city hall|town hall|courthouse|station|park|center|centre|restaurant|cafe|bar|grill|tavern|brewery|liquor|store|shop|market|salon|hotel|motel|bank|warehouse|plant|facility|museum|theater|theatre|stadium|airport|cemetery|dealership|daycare)\M'
        )
        and words !~* '\m(residence|residents? of|residential|home|homes|house(?! of worship)|dwelling|single[- ]family|duplex|townho\w+|apartments?|accessory (structure|building)|carport|porch|garage|backyard|front yard|rear yard|side yard)\M'
    ) as is_home
from words
