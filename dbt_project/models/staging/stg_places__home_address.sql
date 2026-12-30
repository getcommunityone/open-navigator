{{ config(materialized='view') }}

/*
    Which extracted places are private homes (#5560, owner 2026-12-28). One row per event_place row with a numbered street
    address. A numbered address is a home unless the address, or a decision about it, names a business or public place and
    nothing says home. One address in one city has one answer, from every meeting that names it.

    is_home is null for text that starts with a number but may be no address at all ("12 Oaks" as a facility). The public
    views don't show it, because nobody has checked it.
    is_called_home: the record itself says home, house, residence and so on. Only then does the site write "a home"; any
    other hidden address is "an address".

    - A house number is needed. "10th Avenue", "Highway 31", "100 block of" and "54 feet west of" have none.
    - A road or junction (corridor, intersection, street, bridge) is a home's address only when its text also holds a
      house number followed by a named street.
    - A facility with a name of its own ("Oak Hall, 12 Main St"), or a public body's building, is a public place.
    - Places of worship count the same way for every faith.
    - Words inside a street name ("Center Street", "Park Avenue") and the place's own city ("Menlo Park") don't count. Nor does
      the name of a street said without its "Street": "12 Brooks Park", "450 College".
    - A short-term rental is a house that is rented, so it says home.
    - A decision's words count only when it is about that address: its text gives the house number, or the address is its
      main place. A speaker's own address doesn't become a business because the item was about one.

    Nothing is changed for a home here or in event_place: event_place_home holds the answer, and the public views read it.
    Read by event_place_home and ingestion.geocode.home_tracts. It holds addresses, so it is never served.
*/

{%- set suffix = '(street|st|avenue|ave|road|rd|drive|dr|lane|ln|court|ct|boulevard|blvd|way|highway|hwy|place|pl|circle|cir|parkway|pkwy|terrace|trail)' %}
{#- a house number: not an ordinal ("10th"), a count, a block or a county road ("200 North"). "212 10th Avenue" and "12 and 14 Oak St" have one, and
    so do the lettered numbers of some counties ("W123N4567"). #}
{%- set number = "([nsew]\\d{2,5})?[nsew]?\\d{1,6}[a-z]?" %}
{%- set house_number = number ~ "(\\s*(-|/|&|,|and|to)\\s*" ~ number ~ ")*\\s+(?!(and|at|to|block|blk|feet|ft|miles?|mi|acres?)\\M|(north|south|east|west|[nsew])\\.?\\s*([,|]|$))" %}
{#- a road's own number, removed before looking for a house number in running text #}
{%- set road_number = "\\m(highway|hwy|road|route|rte|rt|sr|cr|us|i|interstate|exit)[ .-]*\\d+[a-z]?\\M" %}
{%- set road_types = "('corridor', 'intersection', 'street', 'bridge', 'road', 'highway')" %}
{#- an address with its type left out, or a plain word for one #}
{%- set address_types = "('', 'street_address', 'address', 'property', 'residence', 'residential', 'house', 'home', 'parcel', 'lot')" %}
{%- set named_types = "('facility', 'campus', 'school', 'park', 'government_agency', 'infrastructure')" %}
{#- the street's own name: its first word, and a second one that streets often end in #}
{%- set street_name = "'((north|south|east|west|[ns]?[ew]|[ns])\\.?\\s+)?' || n.street_word || '(\\s+(park|college|center|centre|station|market|plant|school|university|airport))?\\M'" %}

with places as (
    select distinct on (event_place_id)
        event_place_id, extracted_at, analysis_id, place_id, place_type, raw_text, normalized_address, street_address,
        coalesce(nullif(btrim(place_city), ''), city)              as city,
        coalesce(nullif(btrim(place_state_code), ''), state_code)  as state_code,
        concat_ws(' | ', street_address, normalized_address, raw_text, geocode_query) as address_text
    from {{ ref('event_place') }}
    order by event_place_id, extracted_at desc
),

listed as materialized (
    select *,
        coalesce(
            (
                coalesce(place_type, '') not in {{ road_types }}
                and street_address ~* '^\s*#?([nsew]\.?\s+)?{{ house_number }}\S'
            )
            or (
                coalesce(place_type, '') in {{ address_types }}
                and (normalized_address ~* '^\s*#?([nsew]\.?\s+)?{{ house_number }}\S' or raw_text ~* '^\s*#?([nsew]\.?\s+)?{{ house_number }}\S')
            )
            or (
                address_text ~ '\d'
                and regexp_replace(address_text, '{{ road_number }}', ' ', 'gi')
                    ~* '\m{{ house_number }}[a-z0-9.'' ]{2,40}\m{{ suffix }}\M'
            ), false) as is_address,
        coalesce(
            coalesce(place_type, '') not in {{ road_types }}
            and (normalized_address ~* '^\s*#?([nsew]\.?\s+)?{{ house_number }}\S' or raw_text ~* '^\s*#?([nsew]\.?\s+)?{{ house_number }}\S')
        , false) as may_be_address
    from places
),

numbered as materialized (
    select *,
        (regexp_match(address_text, '\d+'))[1] as house_number,
        -- the first word of the street: "oak" in "12 N. Oak Street" and in "12 and 14 Oak Street"
        lower((regexp_match(
            address_text,
            '\d+[a-z]?(?:\s*(?:-|/|&|,|and|to)\s*\d+[a-z]?)*\s+(?:(?:north|south|east|west|[ns]?[ew]|[ns])\.?\s+)?([a-z0-9]+)', 'i'
        ))[1]) as street_word
    from listed
    where is_address or may_be_address
),

decision_refs as (
    select
        d.analysis_id, r.place_id, bool_or(r.is_primary) as is_primary,
        concat_ws(' ', d.headline, d.decision_statement) as said
    from {{ ref('event_decision') }} as d
    cross join lateral (
        select x.place_id, false as is_primary
        from jsonb_array_elements_text(case when jsonb_typeof(d.place_refs) = 'array' then d.place_refs else '[]'::jsonb end) as x(place_id)
        union all
        select d.primary_place_id, true
    ) as r
    where r.place_id is not null
    group by d.event_decision_id, d.extracted_at, d.analysis_id, r.place_id, d.headline, d.decision_statement
),

said as (
    select n.event_place_id, string_agg(d.said, ' | ' order by d.said) as decisions
    from numbered as n
    join decision_refs as d on d.analysis_id = n.analysis_id and d.place_id = n.place_id
    where d.is_primary or d.said ~ ('(^|[^0-9])' || n.house_number || '([^0-9]|$)')
    group by 1
),

-- the city's name goes first ("Gold Bar" is not a bar), then the names of streets
plain as (
    select
        n.*,
        coalesce(n.place_type, '') in {{ named_types }} or n.street_word is null as keeps_name,
{%- for column, text in [('address_words', 'n.address_text'), ('decision_words', 's.decisions')] %}
        regexp_replace(
            regexp_replace(
                replace(lower({{ text }}), coalesce(nullif(lower(btrim(n.city)), ''), '|'), ' '),
                '\m((funeral|nursing) homes?|home depot)\M', ' store ', 'g'),
            '([a-z0-9]+\s+){1,2}{{ suffix }}\M', ' ', 'g') as {{ column }}{{ ',' if not loop.last }}
{%- endfor %}
    from numbered as n
    left join said as s using (event_place_id)
),

words as (
    select
        n.*,
        -- a street said without its "Street": anywhere in the address, and after the house number in a decision's text
        concat_ws(' | ',
            case when n.keeps_name then n.address_words else regexp_replace(n.address_words, '\m' || {{ street_name }}, ' ', 'g') end,
            case when n.keeps_name then n.decision_words
                 else regexp_replace(n.decision_words, '\m' || n.house_number || '[a-z]?(\s*(-|/|&|and|to)\s*\d+[a-z]?)?\s+' || {{ street_name }}, ' ', 'g') end
        ) as words,
        -- the reading calls it a facility and gives it a name, not only an address or a part of someone's property
        (
            coalesce(n.place_type, '') in {{ named_types }}
            and btrim(n.raw_text) ~* '^[a-z]{2}'
            and n.raw_text !~* '\m(barn|shed|leach\w*|septic|driveway|our|my|his|her|their)\M'
        )
        or n.address_text ~* '\m(city|town|village|county|municipal|government|public|police|fire|sheriff\S*|civic|community)\s+(safety\s+)?(hall|building|department|dept|offices?|annex|complex|headquarters)\M'
            as is_named_public_place
    from plain as n
),

judged as (
    select
        event_place_id, extracted_at, place_id, city, state_code, house_number, street_word, is_address,
        -- one home keeps one id in every meeting of its city, so an item's meetings stay linked. An id that is only a count
        -- ("P004") starts again in each meeting.
        case when place_id !~* '^p(lace)?[-_ ]?\d+$' and nullif(btrim(city), '') is not null and nullif(btrim(state_code), '') is not null
             then lower(btrim(city)) || ', ' || upper(btrim(state_code))
             else 'meeting ' || analysis_id end as place_scope,
        coalesce(nullif(btrim(street_address), ''), normalized_address, raw_text) as address,
        coalesce(is_named_public_place, false)
            or words ~* '\m(llc|inc|corp|company|church|mosque|masjid|synagogue|temple|chapel|cathedral|gurdwara|mandir|worship|school|university|college|library|hospital|clinic|city hall|town hall|courthouse|station|park|center|centre|restaurant|cafe|bar|grill|tavern|brewery|liquor|store|shop|market|salon|hotel|motel|bank|warehouse|plant|facility|museum|theater|theatre|stadium|airport|cemetery|dealership|daycare|dispensar(y|ies)|billboards?|(cell|telecommunications?|wireless|communications?) towers?|event (venue|space|studio|hall)|car wash|night ?club|tattoo|pest control|pharmacy)\M'
            as says_business,
        words ~* '\m(residence|residents? of|residential|home|homes|house(?! of worship)|dwelling|single[- ]family|duplex|townho\w+|apartments?|short[- ]term rentals?|accessory (structure|building)|carport|porch|garage|backyard|front yard|rear yard|side yard)\M'
            as says_home,
        -- one home, in so many words: not "40 new homes" or "residential zoning"
        coalesce(words ~* '\m(residence|home(?! (park|improvement))|house(?! (of worship|bill))|dwelling|duplex|townho(me|use)|short[- ]term rental|carport|porch|(back|front|rear|side) ?yard)\M', false)
            as is_called_home
    from words
)

select
    event_place_id,
    extracted_at,
    place_id,
    place_scope,
    address,
    city,
    state_code,
    house_number,
    street_word,
    case when is_address then not (bool_or(says_business) over one_address and not bool_or(says_home) over one_address) end as is_home,
    (bool_or(is_called_home) over one_address)::boolean as is_called_home
from judged
window one_address as (partition by place_scope, place_id)
