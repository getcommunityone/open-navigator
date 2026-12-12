{{ config(materialized='table', tags=['marts', 'venue_event'], unique_key=none) }}

/*
    public_venue (#3380): the registry of public venues, one row per venue. The curated seed (public_venue_seed, the
    venues whose calendar the crawler reads) unioned with venues discovered in our own meetings and on city sites
    (bronze_venue_candidate, `python -m scrapers.venues.discover`).

    A discovered candidate that is a spelling of a seed venue (matched_venue_id, set by the discoverer from the
    seed's name_variants) folds into that seed row: its meeting count adds, its source joins. Other candidates are
    one venue per (jurisdiction, normalized name); a meeting mention and a city facility with the same normalized
    name are one venue with both sources. venue_id = candidate_key || '_' || jurisdiction_id for a discovered venue
    (the seed keeps its own stable ids, so venue_event keeps joining).

    confidence: high = curated, or a venue-type name (amphitheater, civic center, arena ...) on the city's own facility
    list or in 2+ meetings; medium = a venue-type name in 1 meeting, a park on a city facility list or in 3+
    meetings; low = the rest. meeting_count is distinct meetings (readings plus transcript phrase matches).
*/

with seed as (
    select
        venue_id, venue_name, name_variants, jurisdiction_id, operator, website_url, calendar_url, read_method
    from {{ ref('public_venue_seed') }}
),

cand as (
    select
        c.*,
        case
            when c.source = 'meeting' then
                case
                    when c.venue_kind is not null and c.venue_kind <> 'park' and c.meeting_count >= 2 then 3
                    when c.venue_kind is not null and c.venue_kind <> 'park' then 2
                    when c.venue_kind = 'park' and c.meeting_count >= 3 then 2
                    else 1
                end
            else
                case
                    when c.venue_kind is not null and c.venue_kind <> 'park' then 3
                    when c.venue_kind = 'park' then 2
                    else 1
                end
        end as conf_rank
    from {{ ref('stg_venue_candidate') }} c
    join {{ ref('jurisdictions') }} j on j.jurisdiction_id = c.jurisdiction_id
),

folded as (
    -- candidates that are spellings of a seed venue
    select
        matched_venue_id as venue_id,
        string_agg(distinct source, ',' order by source) as sources,
        sum(case when source = 'meeting' then meeting_count else 0 end)::integer as meeting_count,
        max(calendar_feed_url) as calendar_feed_url,
        array_agg(distinct v) filter (where v is not null) as variants
    from cand
    left join lateral unnest(cand.name_variants) v on true
    where matched_venue_id is not null
    group by 1
),

fresh as (
    select
        (candidate_key || '_' || jurisdiction_id) as venue_id,
        jurisdiction_id,
        (array_agg(venue_name order by (source = 'meeting') desc, meeting_count desc, length(venue_name) desc))[1] as venue_name,
        string_agg(distinct source, ',' order by source) as sources,
        sum(case when source = 'meeting' then meeting_count else 0 end)::integer as meeting_count,
        max(conf_rank) as conf_rank,
        (array_agg(venue_kind order by (venue_kind is null), meeting_count desc))[1] as venue_kind,
        (array_agg(address order by (address is null)))[1] as address,
        (array_agg(page_url order by (page_url is null)))[1] as page_url,
        (array_agg(calendar_url order by (calendar_url is null)))[1] as calendar_url,
        (array_agg(calendar_feed_url order by (calendar_feed_url is null)))[1] as calendar_feed_url,
        bool_or(source = 'city_site') as on_city_site
    from cand
    where matched_venue_id is null
    group by candidate_key, jurisdiction_id
),

fresh_variants as (
    select
        (c.candidate_key || '_' || c.jurisdiction_id) as venue_id,
        array_agg(distinct v) filter (where v is not null) as variants
    from cand c
    left join lateral unnest(c.name_variants) v on true
    where c.matched_venue_id is null
    group by 1
),

unioned as (
    select
        s.venue_id,
        s.venue_name,
        (select array_agg(distinct x) from unnest(s.name_variants || coalesce(f.variants, '{}')) x) as name_variants,
        s.jurisdiction_id,
        s.operator,
        s.website_url,
        s.calendar_url,
        s.read_method,
        'seed' || coalesce(',' || f.sources, '') as source,
        3 as conf_rank,
        coalesce(f.meeting_count, 0) as meeting_count,
        null::text as venue_kind,
        null::text as address,
        f.calendar_feed_url
    from seed s
    left join folded f on f.venue_id = s.venue_id

    union all

    select
        x.venue_id,
        x.venue_name,
        coalesce(v.variants, array[x.venue_name]),
        x.jurisdiction_id,
        case when x.on_city_site then j.display_name end,
        null,
        x.calendar_url,
        null,
        x.sources,
        x.conf_rank,
        x.meeting_count,
        x.venue_kind,
        x.address,
        x.calendar_feed_url
    from fresh x
    join {{ ref('jurisdictions') }} j on j.jurisdiction_id = x.jurisdiction_id
    left join fresh_variants v on v.venue_id = x.venue_id
)

select
    u.venue_id::text                         as venue_id,
    u.venue_name::text                       as venue_name,
    u.name_variants::text[]                  as name_variants,
    u.jurisdiction_id::text                  as jurisdiction_id,
    j.state_code::text                       as state_code,
    j.state_name::text                       as state,
    u.operator::text                         as operator,
    u.website_url::text                      as website_url,
    u.calendar_url::text                     as calendar_url,
    u.read_method::text                      as read_method,
    u.source::text                           as source,
    (case u.conf_rank when 3 then 'high' when 2 then 'medium' else 'low' end)::text as confidence,
    u.meeting_count::integer                 as meeting_count,
    u.venue_kind::text                       as venue_kind,
    u.address::text                          as address,
    u.calendar_feed_url::text                as calendar_feed_url
from unioned u
join {{ ref('jurisdictions') }} j on j.jurisdiction_id = u.jurisdiction_id
