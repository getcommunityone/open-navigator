{#-
    How a reading's place (one object of structured_analysis->'places') is read (#5675). The full readings write raw_text,
    normalized_address and place_type. The lighter ones, since 23 November 2026, write the words as place_raw, raw, name and
    other names, the kind as type or kind, and no city. `p` is the place, a jsonb expression.
-#}

{#- The words of the place, as the meeting said them. A verbatim mention comes before a site's name. -#}
{% macro reading_place_words(p) -%}
coalesce(
{%- for key in ['raw_text', 'place_raw', 'raw', 'raw_name', 'name_raw', 'raw_mention', 'address_raw', 'address', 'name', 'label',
                'site_name', 'site_name_raw', 'site'] %}
    nullif(btrim({{ p }}->>'{{ key }}'), ''){{ ',' if not loop.last }}
{%- endfor %}
)
{%- endmacro %}


{#- True when the words start with a house number: "12 Oak Street", not "9th Avenue" or "12 acres". -#}
{% macro starts_with_house_number(words) -%}
coalesce(
    {{ words }} ~* '^#?([nsew]\.?\s+)?\d+[a-z]?(\s*[-/]\s*(\d+[a-z]?|[a-z]))?\s+[a-z0-9]'
    and {{ words }} !~* '^\d+\s+(acres?|units?|blocks?|lots?|parcels?|homes?|houses|feet|foot|miles?|percent|hundred|square)\M'
, false)
{%- endmacro %}


{#- The kind of place. A full reading's place_type is kept as it is; a lighter one's becomes the word the marts know. -#}
{% macro reading_place_type(p) -%}
{%- set said -%}
nullif(regexp_replace(lower(btrim(coalesce({{ p }}->>'place_type', {{ p }}->>'type', {{ p }}->>'kind', {{ p }}->>'place_kind', ''))), '[\s-]+', '_', 'g'), '')
{%- endset -%}
case
    when {{ p }} ? 'normalized_address' then {{ p }}->>'place_type'
    when {{ starts_with_house_number(reading_place_words(p)) }}
         and coalesce({{ said }}, 'address') in ('street_address', 'address', 'property_address', 'residential_address', 'property',
             'subject_property', 'adjacent_property', 'residence', 'home', 'house', 'parcel', 'location', 'site', 'project_site')
        then 'street_address'
    when {{ said }} in ('named_site', 'site', 'project_site', 'business', 'building', 'location', 'venue', 'special_event_location',
                        'cemetery', 'police_facility') then 'facility'
    when {{ said }} = 'school_site' then 'school'
    when {{ said }} in ('road', 'highway', 'county_road', 'proposed_road', 'street_segment', 'road_segment', 'named_street')
        then 'street'
    when {{ said }} in ('area', 'community', 'district', 'historic_district', 'named_historic_district') then 'neighborhood'
    when {{ said }} = 'parcels' then 'parcel'
    else {{ said }}
end
{%- endmacro %}


{% macro reading_place_street(p) -%}
coalesce(
    {{ p }}->>'street_address',
    case when not {{ p }} ? 'normalized_address' and {{ reading_place_type(p) }} = 'street_address'
         then btrim(split_part({{ reading_place_words(p) }}, ',', 1)) end
)
{%- endmacro %}


{#- A place stored with none of its words, by a build that didn't know the name its reading gave them. -#}
{% macro is_blank_place(t) -%}
coalesce({{ t }}.raw_text, {{ t }}.normalized_address, {{ t }}.street_address, {{ t }}.geocode_query) is null
{%- endmacro %}


{#- post_hook of bronze_places_from_ai: fills the blank places from their own reading. It only ever fills an empty column. -#}
{% macro fill_blank_bronze_places() -%}
update {{ this }} as t
set raw_text = {{ reading_place_words('x.p') }},
    place_type = coalesce(t.place_type, {{ reading_place_type('x.p') }}),
    street_address = {{ reading_place_street('x.p') }}
from {{ source('bronze', 'bronze_events_analysis_ai') }} as a
cross join lateral jsonb_array_elements(
    case when jsonb_typeof(a.structured_analysis->'places') = 'array' then a.structured_analysis->'places' else '[]'::jsonb end
) as x(p)
where a.id = t.source_event_id and a.created_at = t.extracted_at  -- an id can come back on another reading
  and x.p->>'place_id' = t.place_id
  and {{ is_blank_place('t') }}
  and {{ reading_place_words('x.p') }} is not null
{%- endmacro %}


{#- post_hook of event_place: the same for the rows it already holds, found by meeting, place and time of reading. -#}
{% macro fill_blank_event_places() -%}
update {{ this }} as t
set raw_text = r.raw_text, place_type = coalesce(t.place_type, r.place_type), street_address = r.street_address,
    place_city = coalesce(t.place_city, r.place_city), place_state_code = coalesce(t.place_state_code, r.place_state_code),
    geocode_query = r.geocode_query
from {{ ref('int_event_place__reading') }} as r
where r.analysis_id = t.analysis_id and r.place_id = t.place_id and r.extracted_at = t.extracted_at
  and {{ is_blank_place('t') }}
  and r.raw_text is not null
{%- endmacro %}
