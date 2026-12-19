{{
    config(
        materialized='table',
        pre_hook=["set local enable_nestloop = off"]
    )
}}

/*
    gold.meeting_decision_item / public.meeting_decision_item (#3354) — every decided agenda item
    from Pass 2 meeting reads, enriched deterministically (code only, no paid model) with:
      - amount_usd: largest dollar figure spoken in the item title (falling back to the item's
        served turns) via regex ($52 million, $497,000, $75,592.38, $250K, etc.);
      - location_text: deduplicated place, road_address and project mentions from
        public.meeting_reading_mention inside the item's turn window;
      - businesses: deduplicated organization mentions from public.meeting_reading_mention
        inside the item's turn window (never person — private residents are excluded);
      - location_lat / location_lon: exact match only against event_place_geocoded rows with
        geocode_status = 'ok' in the same city and state; null when unmatched (never guessed).

    Privacy (AGENTS.md "Privacy and data ethics"):
      - Reads ONLY privacy-filtered meeting_reading_turn and meeting_reading_mention (so flagged
        turns, student turns and resident house numbers are already removed upstream).
      - Excludes school-board recordings (int_school_board_recording).
      - Private residents (mention_kind = 'person') are never placed in businesses[].

    Grain: one row per (video_id, item_id) with a vote and a known jurisdiction_id.
    PK: meeting_decision_item_id = md5(video_id || '|' || item_id)
    FK: (video_id, item_id) -> meeting_reading_vote; jurisdiction_id -> jurisdictions;
        topic_id -> civicsearch_topic
*/

with latest as (
    select video_id, transcript_id, items
    from {{ ref('stg_meeting_pass2') }}
    where is_latest_passed
),

-- One start/end turn_no window per item in the meeting's latest passed read.
item_starts as (
    select
        l.video_id,
        i.value ->> 'item_id' as item_id,
        t.turn_no as start_turn_no,
        lead(t.turn_no) over (
            partition by l.video_id
            order by t.turn_no nulls last, i.value ->> 'item_id'
        ) as next_turn_no
    from latest as l
    cross join lateral jsonb_array_elements(l.items) as i(value)
    left join {{ ref('meeting_reading_turn') }} as t
      on t.video_id = l.video_id
     and t.transcript_id = l.transcript_id
     and t.turn_id = i.value ->> 'turn_id'
),

votes as (
    select
        v.video_id,
        v.item_id,
        coalesce(nullif(trim(v.item_title), ''), v.item_id) as title,
        coalesce(v.derived_outcome, v.result) as result,
        v.ayes,
        v.nays,
        (coalesce(v.nays, 0) > 0) as is_split,
        v.topic_id,
        v.start_seconds,
        rm.meeting_date,
        v.jurisdiction_id,
        j.name as jurisdiction_name,
        v.state_code,
        v.state,
        s.start_turn_no,
        s.next_turn_no
    from {{ ref('meeting_reading_vote') }} as v
    left join item_starts as s
      on s.video_id = v.video_id and s.item_id = v.item_id
    left join {{ ref('int_recorded_meeting') }} as rm
      on rm.video_id = v.video_id
    join {{ ref('jurisdictions') }} as j
      on j.jurisdiction_id = v.jurisdiction_id
    where v.jurisdiction_id is not null
      and not exists (
          select 1 from {{ ref('int_school_board_recording') }} as sb
          where sb.video_id = v.video_id
      )
),

-- Dollar amounts in item titles (preferred over body turns so contract titles win cleanly).
title_amounts as (
    select
        v.video_id,
        v.item_id,
        max(
            case
                when m[1] ~ '^[0-9][0-9,]*(?:\.[0-9]+)?$' then
                    replace(m[1], ',', '')::numeric * case lower(coalesce(m[2], ''))
                        when 'billion' then 1000000000::numeric
                        when 'b' then 1000000000::numeric
                        when 'million' then 1000000::numeric
                        when 'm' then 1000000::numeric
                        when 'thousand' then 1000::numeric
                        when 'k' then 1000::numeric
                        else 1::numeric
                    end
            end
        ) as amount_usd
    from votes as v
    cross join lateral regexp_matches(
        v.title,
        '\$\s*([0-9][0-9,]*(?:\.[0-9]+)?)(?:\s*(billion|million|thousand|[bmk])\y)?',
        'gi'
    ) as m
    group by v.video_id, v.item_id
),

-- Dollar amounts spoken inside the item's served turn window (only when title had none).
dollar_turns as materialized (
    select video_id, turn_no, text
    from {{ ref('meeting_reading_turn') }}
    where text like '%$%'
),

turn_amounts as (
    select
        v.video_id,
        v.item_id,
        max(
            case
                when m[1] ~ '^[0-9][0-9,]*(?:\.[0-9]+)?$' then
                    replace(m[1], ',', '')::numeric * case lower(coalesce(m[2], ''))
                        when 'billion' then 1000000000::numeric
                        when 'b' then 1000000000::numeric
                        when 'million' then 1000000::numeric
                        when 'm' then 1000000::numeric
                        when 'thousand' then 1000::numeric
                        when 'k' then 1000::numeric
                        else 1::numeric
                    end
            end
        ) as amount_usd
    from votes as v
    left join title_amounts as ta
      on ta.video_id = v.video_id and ta.item_id = v.item_id
    join dollar_turns as t
      on t.video_id = v.video_id
     and v.start_turn_no is not null
     and t.turn_no >= v.start_turn_no
     and (v.next_turn_no is null or t.turn_no < v.next_turn_no)
    cross join lateral regexp_matches(
        t.text,
        '\$\s*([0-9][0-9,]*(?:\.[0-9]+)?)(?:\s*(billion|million|thousand|[bmk])\y)?',
        'gi'
    ) as m
    where ta.amount_usd is null
    group by v.video_id, v.item_id
),

-- Privacy-filtered mentions inside each item's turn window.
window_mentions as (
    select
        v.video_id,
        v.item_id,
        m.mention_kind,
        m.mention_text
    from votes as v
    join {{ ref('meeting_reading_mention') }} as m
      on m.video_id = v.video_id
     and v.start_turn_no is not null
    join {{ ref('meeting_reading_turn') }} as t
      on t.video_id = m.video_id and t.turn_id = m.turn_id
     and t.turn_no >= v.start_turn_no
     and (v.next_turn_no is null or t.turn_no < v.next_turn_no)
    where m.mention_kind in ('place', 'road_address', 'project', 'organization')
),

-- Case-insensitive dedup keeping the earliest alphabetical spelling deterministically.
dedup_locs as (
    select distinct on (video_id, item_id, lower(mention_text))
        video_id, item_id, mention_text
    from window_mentions
    where mention_kind in ('place', 'road_address', 'project')
    order by video_id, item_id, lower(mention_text), mention_text
),

dedup_biz as (
    select distinct on (video_id, item_id, lower(mention_text))
        video_id, item_id, mention_text
    from window_mentions
    where mention_kind = 'organization'
    order by video_id, item_id, lower(mention_text), mention_text
),

locs_agg as (
    select
        video_id,
        item_id,
        array_agg(mention_text order by lower(mention_text), mention_text) as location_text
    from dedup_locs
    group by video_id, item_id
),

biz_agg as (
    select
        video_id,
        item_id,
        array_agg(mention_text order by lower(mention_text), mention_text) as businesses
    from dedup_biz
    group by video_id, item_id
),

-- Exact geocoded matches only (same state and city, geocode_status = 'ok'); never guess.
-- Materialized once so the partitioned event_place view is not scanned twice.
geocoded_src as materialized (
    select
        event_place_id,
        upper(place_state_code) as state_code,
        lower(place_city) as city_lower,
        raw_text,
        normalized_address,
        latitude::double precision as lat,
        longitude::double precision as lon
    from {{ ref('event_place_geocoded') }}
    where geocode_status = 'ok'
      and latitude is not null
      and longitude is not null
      and place_city is not null
      and place_state_code is not null
),

geocoded_exact as (
    select distinct on (state_code, city_lower, lower(key_text))
        state_code,
        city_lower,
        lower(key_text) as key_lower,
        lat,
        lon
    from (
        select state_code, city_lower, raw_text as key_text, lat, lon, event_place_id
        from geocoded_src
        where raw_text is not null
        union all
        select state_code, city_lower, normalized_address as key_text, lat, lon, event_place_id
        from geocoded_src
        where normalized_address is not null
    ) g
    order by state_code, city_lower, lower(key_text), event_place_id
),

item_pin as (
    select distinct on (v.video_id, v.item_id)
        v.video_id,
        v.item_id,
        g.lat as location_lat,
        g.lon as location_lon
    from votes as v
    join dedup_locs as dl
      on dl.video_id = v.video_id and dl.item_id = v.item_id
    join geocoded_exact as g
      on g.state_code = upper(v.state_code)
     and g.city_lower = lower(v.jurisdiction_name)
     and g.key_lower = lower(dl.mention_text)
    order by v.video_id, v.item_id, lower(dl.mention_text), dl.mention_text
)

select
    md5(v.video_id || '|' || v.item_id)::text                     as meeting_decision_item_id,
    v.video_id::text                                              as video_id,
    v.item_id::text                                               as item_id,
    v.title::text                                                 as title,
    v.result::text                                                as result,
    v.ayes::integer                                               as ayes,
    v.nays::integer                                               as nays,
    v.is_split::boolean                                           as is_split,
    nullif(coalesce(ta.amount_usd, tr.amount_usd), 0)::numeric    as amount_usd,
    coalesce(la.location_text, array[]::text[])::text[]           as location_text,
    p.location_lat::double precision                              as location_lat,
    p.location_lon::double precision                              as location_lon,
    coalesce(ba.businesses, array[]::text[])::text[]              as businesses,
    v.topic_id::integer                                           as topic_id,
    v.start_seconds::integer                                      as start_seconds,
    v.meeting_date::date                                          as meeting_date,
    v.jurisdiction_id::text                                       as jurisdiction_id,
    v.state_code::text                                            as state_code,
    v.state::text                                                 as state
from votes as v
left join title_amounts as ta on ta.video_id = v.video_id and ta.item_id = v.item_id
left join turn_amounts as tr on tr.video_id = v.video_id and tr.item_id = v.item_id
left join locs_agg as la on la.video_id = v.video_id and la.item_id = v.item_id
left join biz_agg as ba on ba.video_id = v.video_id and ba.item_id = v.item_id
left join item_pin as p on p.video_id = v.video_id and p.item_id = v.item_id
