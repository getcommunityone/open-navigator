{{
    config(
        materialized='table',
        unique_key=['level', 'state_code', 'county', 'city'],
        post_hook=["{{ gold_pk_post_hook('level, state_code, county, city') }}"]
    )
}}

/*
    Stats Aggregates - Multi-level statistics with trending causes
    
    Builds jurisdiction_state_aggregate table with:
    - Nonprofit counts and financials by geography
    - Event counts, person counts, leader counts, bill counts
    - Trending causes (JSON) based on decisions in last 90 days

    Levels: national, state, county, city, jurisdiction

    Data Sources:
    - int_nonprofits_unified: Nonprofit counts, revenue, assets
    - event_documents (document_type = 'transcript'): Recorded meeting counts (events_count)
    - mdm_person: Person counts (people in the geography)
    - contact_official: Civic leader counts (leaders_count)
    - mdm_bridge_person_organization: Nonprofit board/leader counts
      (nonprofit_leaders_count — a DISTINCT, additive population)
    - bills: OpenStates bill counts (bills_count)
    - legislative_item: Legislation counts by level and type (legislation_by_type)
    - mdm_organization (last_seen_year >= 2024): Organization counts by org_type (organizations_by_type)
    - event_documents / meeting_reading / meeting_reading_vote / organization_event / venue_event:
      Event counts by kind (events_by_kind)
    - event_policy_decision (+ int_jurisdictions): Decision counts by jurisdiction
    - int_trending_causes_by_jurisdiction: Trending causes by jurisdiction
*/

-- CTE for base nonprofits data.
-- Reads int_nonprofits_unified — the reproducible dbt builder of the former
-- phantom bronze_organizations_nonprofits table (IRS base LEFT JOIN NCCS on EIN).
-- Only the columns used below: this CTE and census_validated_nonprofits are each stored on disk (#3827).
WITH base_nonprofits AS (
    SELECT state_code, city, census_county_name, irs_revenue_amt, irs_asset_amt
    FROM {{ ref('int_nonprofits_unified') }}
),

-- Authoritative Census Gazetteer county reference, used to scrub NCCS
-- cross-state mis-geocoding (see census_validated_nonprofits below).
census_counties AS (
    SELECT DISTINCT
        usps AS state_code,
        UPPER(TRIM(name)) AS county_name_norm
    FROM {{ source('bronze', 'bronze_jurisdictions_counties') }}
),

-- Distinct county names that exist in Census for ANY state. A county name in
-- this list that does NOT match the org's own state is a cross-state leak.
census_county_names_any AS (
    SELECT DISTINCT county_name_norm
    FROM census_counties
),

-- Cross-state county-grain leak fix.
-- NCCS occasionally attaches a county name from the WRONG state (e.g.
-- "Tuscaloosa County" appearing under FL/MS/WA/TX/DC ...). The raw county_fips
-- on the legacy data is unreliable too (Tuscaloosa rows carry fips 11250, a DC
-- prefix), so FIPS-prefix matching is not trustworthy here. Instead we validate
-- the (state_code, census_county_name) pair against the authoritative Census
-- Gazetteer county list:
--   * KEEP rows whose county name is a real county IN the org's own state.
--   * KEEP rows whose county name is NOT a Census county anywhere
--     (US territories, accented/abbreviated names like "Doña Ana County",
--      PR Municipios) — these have no cross-state ambiguity to resolve.
--   * DROP rows whose county name is a real county but belongs ONLY to a
--     DIFFERENT state — the actual mis-geocoded leak (~24k of 1.66M orgs).
-- Applied once here so every county-grain CTE downstream is clean.
census_validated_nonprofits AS (
    SELECT bn.*
    FROM base_nonprofits bn
    LEFT JOIN census_counties cc
        ON bn.state_code = cc.state_code
        AND UPPER(TRIM(bn.census_county_name)) = cc.county_name_norm
    LEFT JOIN census_county_names_any cna
        ON UPPER(TRIM(bn.census_county_name)) = cna.county_name_norm
    WHERE bn.census_county_name IS NULL          -- no county claim, nothing to validate
       OR cc.county_name_norm IS NOT NULL        -- valid county IN this state
       OR cna.county_name_norm IS NULL           -- not a Census county anywhere (territory/format)
),

nonprofit_stats AS (
    -- Aggregate nonprofit data by state and county (cross-state leak scrubbed)
    SELECT
        state_code,
        census_county_name as county,
        COUNT(*) as nonprofits_count,
        COALESCE(SUM(irs_revenue_amt), 0) as total_revenue,
        COALESCE(SUM(irs_asset_amt), 0) as total_assets
    FROM census_validated_nonprofits
    WHERE state_code IS NOT NULL
    GROUP BY state_code, census_county_name
),

nonprofit_city_stats AS (
    -- Aggregate nonprofit data by city (NEW!)
    SELECT
        state_code,
        city,
        COUNT(*) as nonprofits_count,
        COALESCE(SUM(irs_revenue_amt), 0) as total_revenue,
        COALESCE(SUM(irs_asset_amt), 0) as total_assets
    FROM base_nonprofits
    WHERE state_code IS NOT NULL AND city IS NOT NULL AND city != ''
    GROUP BY state_code, city
),

city_to_county_map AS (
    -- Map cities to their primary county (most nonprofits in that county)
    -- FIX: Order by COUNT DESC to pick the county with most orgs, not alphabetically!
    WITH city_county_counts AS (
        SELECT
            state_code,
            city,
            census_county_name,
            COUNT(*) as org_count
        -- Use the leak-scrubbed set so a city's primary county can never be a
        -- cross-state mis-geocoded county name.
        FROM census_validated_nonprofits
        WHERE city IS NOT NULL AND city != ''
          AND census_county_name IS NOT NULL
        GROUP BY state_code, city, census_county_name
    )
    SELECT DISTINCT ON (state_code, city)
        state_code,
        city,
        census_county_name as primary_county
    FROM city_county_counts
    ORDER BY state_code, city, org_count DESC  -- Largest county first!
),

-- Recorded meetings with a transcript from the served event_documents mart (#3404).
-- Decision: web_docs/docs/development/stats-aggregate-sources.md
transcript_events AS (
    SELECT
        state_code,
        jurisdiction_type,
        jurisdiction_name,
        NULLIF(TRIM(city), '') AS city
    FROM {{ ref('event_documents') }}
    WHERE document_type = 'transcript'
),

event_state_stats AS (
    SELECT
        state_code,
        COUNT(*) AS events_count
    FROM transcript_events
    WHERE state_code IS NOT NULL
    GROUP BY state_code
),

event_city_stats AS (
    -- Non-county transcripts keyed on UPPER city/place name for city rows and city->county rollup.
    SELECT
        state_code,
        {{ normalize_place_key("COALESCE(city, NULLIF(TRIM(jurisdiction_name), ''))") }} AS city_upper,
        COUNT(*) AS events_count
    FROM transcript_events
    WHERE state_code IS NOT NULL
      AND jurisdiction_type IS DISTINCT FROM 'county'
      AND COALESCE(city, NULLIF(TRIM(jurisdiction_name), '')) IS NOT NULL
    GROUP BY 1, 2
),

event_county_direct AS (
    -- County-government transcripts matched directly to the county row.
    SELECT
        state_code,
        UPPER(
            CASE
                WHEN TRIM(jurisdiction_name) ~* '(county|parish|borough|municipality|census area)$'
                    THEN TRIM(jurisdiction_name)
                ELSE TRIM(jurisdiction_name) || ' County'
            END
        ) AS county_upper,
        COUNT(*) AS events_count
    FROM transcript_events
    WHERE state_code IS NOT NULL
      AND jurisdiction_type = 'county'
      AND NULLIF(TRIM(jurisdiction_name), '') IS NOT NULL
    GROUP BY 1, 2
),

county_event_stats AS (
    -- County total = direct county-government meetings + city meetings mapped to primary county.
    SELECT
        state_code,
        county_upper,
        SUM(events_count) AS events_count
    FROM (
        SELECT state_code, county_upper, events_count
        FROM event_county_direct
        UNION ALL
        SELECT
            c2c.state_code,
            UPPER(c2c.primary_county) AS county_upper,
            SUM(es.events_count) AS events_count
        FROM event_city_stats es
        JOIN (
            SELECT DISTINCT ON (state_code, UPPER(city))
                state_code, UPPER(city) AS city_upper, primary_county
            FROM city_to_county_map
            ORDER BY state_code, UPPER(city)
        ) c2c ON es.city_upper = c2c.city_upper AND es.state_code = c2c.state_code
        GROUP BY c2c.state_code, UPPER(c2c.primary_county)
    ) combined
    GROUP BY state_code, county_upper
),

-- Person counts from the MDM person master, by geography.
-- mdm_person exposes lowercase `city_norm` and `state_code`; there is no county column.
person_stats AS (
    SELECT
        state_code,
        city_norm,
        COUNT(*) as persons_count
    FROM {{ ref('mdm_person') }}
    WHERE state_code IS NOT NULL
    GROUP BY state_code, city_norm
),

-- Leader counts. Two DIFFERENT id namespaces that CANNOT be deduped across each other,
-- so we SUM the two counts rather than UNION-distinct:
--   1. contact_official: elected + government officials
--      (keyed by state_code + jurisdiction text place name).
--   2. mdm_bridge_person_organization: nonprofit board members / leaders
--      (DISTINCT officer_person_uid where they hold a leadership flag,
--       keyed by state_code + city_norm).
leader_official_stats AS (
    SELECT
        state_code,
        jurisdiction,
        COUNT(*) as officials_count
    FROM {{ ref('contact_official') }}
    WHERE state_code IS NOT NULL
    GROUP BY state_code, jurisdiction
),

-- Distinct leaders per city, per state and nationally from ONE sort of the 34-million-row bridge (#3827, #3647).
-- Three COUNT(DISTINCT)s meant three sorts of about 2 GB each, and Postgres keeps every sort's temporary files until the
-- statement ends, which went over temp_file_limit. Instead each person's rows are put in (person, state, city) order
-- and the first one nationally, in each state and in each city is marked. All three windows share that order.
leader_place_stats AS MATERIALIZED (
    SELECT
        state_code,
        city_norm,
        COUNT(*) FILTER (WHERE nth_in_city = 1)     AS city_count,
        COUNT(*) FILTER (WHERE nth_in_state = 1)    AS state_part,     -- sums to the state's distinct leaders
        COUNT(*) FILTER (WHERE nth_nationally = 1)  AS national_part   -- sums to the nation's distinct leaders
    FROM (
        SELECT
            state_code,
            city_norm,
            ROW_NUMBER() OVER (PARTITION BY officer_person_uid, state_code, city_norm) AS nth_in_city,
            ROW_NUMBER() OVER (PARTITION BY officer_person_uid, state_code ORDER BY city_norm) AS nth_in_state,
            ROW_NUMBER() OVER (PARTITION BY officer_person_uid ORDER BY state_code, city_norm) AS nth_nationally
        FROM {{ ref('mdm_bridge_person_organization') }}
        WHERE officer_person_uid IS NOT NULL
          AND (is_officer OR is_director_trustee OR is_key_employee OR is_institutional_trustee)
    ) AS leader_row
    GROUP BY state_code, city_norm
),

leader_board_stats AS (
    SELECT state_code, city_norm, city_count AS board_count
    FROM leader_place_stats
    WHERE state_code IS NOT NULL
),

leader_board_state_stats AS (
    SELECT state_code, SUM(state_part) AS board_count
    FROM leader_place_stats
    WHERE state_code IS NOT NULL
    GROUP BY state_code
),

bill_stats AS (
    -- Count OpenStates bills from the served gold bills model (#3404).
    SELECT
        state_code,
        COUNT(*) AS bills_count
    FROM {{ ref('bills') }}
    WHERE state_code IS NOT NULL
    GROUP BY state_code
),

-- Legislation counts by level and item_type from legislative_item (#3404).
legislation_typed AS (
    SELECT
        li.state_code,
        CASE
            WHEN li.level = 'state' AND li.item_type = 'bill' THEN 'state_bill'
            WHEN li.level = 'state' AND li.item_type = 'resolution' THEN 'state_resolution'
            WHEN li.item_type = 'ballot_measure' THEN 'ballot_measure'
            WHEN li.level = 'local' AND li.item_type = 'ordinance' THEN 'local_ordinance'
            WHEN li.level = 'local' AND li.item_type = 'resolution' THEN 'local_resolution'
            ELSE li.level || '_' || li.item_type
        END AS item_kind,
        CASE
            WHEN li.level = 'local' AND j.jurisdiction_type = 'county' THEN 'county'
            WHEN li.level = 'local' AND j.name IS NOT NULL THEN 'city'
            ELSE 'state'
        END AS grain,
        CASE
            WHEN li.level = 'local' AND j.jurisdiction_type = 'county' THEN UPPER(j.name)
            WHEN li.level = 'local' AND j.name IS NOT NULL THEN {{ normalize_place_key('j.name') }}
        END AS place_key
    FROM {{ ref('legislative_item') }} li
    LEFT JOIN {{ ref('int_jurisdictions') }} j ON j.jurisdiction_id = li.jurisdiction_id
),

legislation_national_by_type AS (
    SELECT COALESCE(jsonb_object_agg(item_kind, cnt), '{}'::jsonb) AS legislation_by_type
    FROM (
        SELECT item_kind, COUNT(*)::INTEGER AS cnt
        FROM legislation_typed
        GROUP BY item_kind
    ) t
),

legislation_state_by_type AS (
    SELECT state_code, jsonb_object_agg(item_kind, cnt) AS legislation_by_type
    FROM (
        SELECT state_code, item_kind, COUNT(*)::INTEGER AS cnt
        FROM legislation_typed
        WHERE state_code IS NOT NULL
        GROUP BY state_code, item_kind
    ) t
    GROUP BY state_code
),

legislation_county_by_type AS (
    SELECT state_code, place_key AS county_upper, jsonb_object_agg(item_kind, cnt) AS legislation_by_type
    FROM (
        SELECT state_code, place_key, item_kind, COUNT(*)::INTEGER AS cnt
        FROM legislation_typed
        WHERE grain = 'county' AND state_code IS NOT NULL AND place_key IS NOT NULL
        GROUP BY state_code, place_key, item_kind
    ) t
    GROUP BY state_code, place_key
),

legislation_city_by_type AS (
    SELECT state_code, place_key AS city_upper, jsonb_object_agg(item_kind, cnt) AS legislation_by_type
    FROM (
        SELECT state_code, place_key, item_kind, COUNT(*)::INTEGER AS cnt
        FROM legislation_typed
        WHERE grain = 'city' AND state_code IS NOT NULL AND place_key IS NOT NULL
        GROUP BY state_code, place_key, item_kind
    ) t
    GROUP BY state_code, place_key
),

-- Organization counts by org_type, seen in 2024 or later (#3404).
org_recent_base AS (
    SELECT
        state_code,
        NULLIF(TRIM(city_norm), '') AS city_norm,
        org_type
    FROM {{ ref('mdm_organization') }}
    WHERE last_seen_year >= 2024
      AND org_type IS NOT NULL
),

org_national_by_type AS (
    SELECT COALESCE(jsonb_object_agg(org_type, cnt), '{}'::jsonb) AS organizations_by_type
    FROM (
        SELECT org_type, COUNT(*)::INTEGER AS cnt
        FROM org_recent_base
        GROUP BY org_type
    ) t
),

org_state_by_type AS (
    SELECT state_code, jsonb_object_agg(org_type, cnt) AS organizations_by_type
    FROM (
        SELECT state_code, org_type, COUNT(*)::INTEGER AS cnt
        FROM org_recent_base
        WHERE state_code IS NOT NULL
        GROUP BY state_code, org_type
    ) t
    GROUP BY state_code
),

org_city_counts AS (
    SELECT
        state_code,
        UPPER(city_norm) AS city_upper,
        org_type,
        COUNT(*)::INTEGER AS cnt
    FROM org_recent_base
    WHERE state_code IS NOT NULL AND city_norm IS NOT NULL
    GROUP BY state_code, UPPER(city_norm), org_type
),

org_city_by_type AS (
    SELECT state_code, city_upper, jsonb_object_agg(org_type, cnt) AS organizations_by_type
    FROM org_city_counts
    GROUP BY state_code, city_upper
),

org_county_by_type AS (
    SELECT state_code, county_upper, jsonb_object_agg(org_type, cnt) AS organizations_by_type
    FROM (
        SELECT
            c2c.state_code,
            UPPER(c2c.primary_county) AS county_upper,
            oc.org_type,
            SUM(oc.cnt)::INTEGER AS cnt
        FROM org_city_counts oc
        JOIN (
            SELECT DISTINCT ON (state_code, UPPER(city))
                state_code, UPPER(city) AS city_upper, primary_county
            FROM city_to_county_map
            ORDER BY state_code, UPPER(city)
        ) c2c ON oc.city_upper = c2c.city_upper AND oc.state_code = c2c.state_code
        GROUP BY c2c.state_code, UPPER(c2c.primary_county), oc.org_type
    ) t
    GROUP BY state_code, county_upper
),

-- Other event kinds for events_by_kind (#3404):
-- meetings_read_in_full, votes_recorded, organization_events, public_venue_events.
-- (meetings_with_transcript reuses transcript_events / event_*_stats above.)
other_events_geo AS (
    SELECT
        'meetings_read_in_full'::TEXT AS event_kind,
        mr.state_code,
        CASE WHEN j.jurisdiction_type = 'county' THEN 'county' WHEN j.name IS NOT NULL THEN 'city' END AS grain,
        CASE
            WHEN j.jurisdiction_type = 'county' THEN UPPER(j.name)
            WHEN j.name IS NOT NULL THEN {{ normalize_place_key('j.name') }}
        END AS place_key
    FROM {{ ref('meeting_reading') }} mr
    LEFT JOIN {{ ref('int_jurisdictions') }} j ON j.jurisdiction_id = mr.jurisdiction_id

    UNION ALL

    SELECT
        'votes_recorded'::TEXT AS event_kind,
        mv.state_code,
        CASE WHEN j.jurisdiction_type = 'county' THEN 'county' WHEN j.name IS NOT NULL THEN 'city' END AS grain,
        CASE
            WHEN j.jurisdiction_type = 'county' THEN UPPER(j.name)
            WHEN j.name IS NOT NULL THEN {{ normalize_place_key('j.name') }}
        END AS place_key
    FROM {{ ref('meeting_reading_vote') }} mv
    LEFT JOIN {{ ref('int_jurisdictions') }} j ON j.jurisdiction_id = mv.jurisdiction_id

    UNION ALL

    SELECT
        'organization_events'::TEXT AS event_kind,
        oe.state_code,
        CASE WHEN NULLIF(TRIM(oe.city), '') IS NOT NULL THEN 'city' END AS grain,
        CASE WHEN NULLIF(TRIM(oe.city), '') IS NOT NULL THEN UPPER(TRIM(oe.city)) END AS place_key
    FROM {{ ref('organization_event') }} oe

    UNION ALL

    SELECT
        'public_venue_events'::TEXT AS event_kind,
        ve.state_code,
        CASE WHEN j.jurisdiction_type = 'county' THEN 'county' WHEN j.name IS NOT NULL THEN 'city' END AS grain,
        CASE
            WHEN j.jurisdiction_type = 'county' THEN UPPER(j.name)
            WHEN j.name IS NOT NULL THEN {{ normalize_place_key('j.name') }}
        END AS place_key
    FROM {{ ref('venue_event') }} ve
    LEFT JOIN {{ ref('int_jurisdictions') }} j ON j.jurisdiction_id = ve.jurisdiction_id
),

events_national_by_kind AS (
    SELECT COALESCE(jsonb_object_agg(event_kind, cnt), '{}'::jsonb) AS events_by_kind
    FROM (
        SELECT 'meetings_with_transcript'::TEXT AS event_kind, COUNT(*)::INTEGER AS cnt
        FROM transcript_events
        HAVING COUNT(*) > 0
        UNION ALL
        SELECT event_kind, COUNT(*)::INTEGER AS cnt
        FROM other_events_geo
        GROUP BY event_kind
        HAVING COUNT(*) > 0
    ) t
),

events_state_by_kind AS (
    SELECT state_code, jsonb_object_agg(event_kind, cnt) AS events_by_kind
    FROM (
        SELECT state_code, 'meetings_with_transcript'::TEXT AS event_kind, events_count::INTEGER AS cnt
        FROM event_state_stats
        WHERE events_count > 0
        UNION ALL
        SELECT state_code, event_kind, COUNT(*)::INTEGER AS cnt
        FROM other_events_geo
        WHERE state_code IS NOT NULL
        GROUP BY state_code, event_kind
        HAVING COUNT(*) > 0
    ) t
    GROUP BY state_code
),

events_city_by_kind AS (
    SELECT state_code, city_upper, jsonb_object_agg(event_kind, cnt) AS events_by_kind
    FROM (
        SELECT state_code, city_upper, 'meetings_with_transcript'::TEXT AS event_kind, events_count::INTEGER AS cnt
        FROM event_city_stats
        WHERE events_count > 0
        UNION ALL
        SELECT state_code, place_key AS city_upper, event_kind, COUNT(*)::INTEGER AS cnt
        FROM other_events_geo
        WHERE grain = 'city' AND state_code IS NOT NULL AND place_key IS NOT NULL
        GROUP BY state_code, place_key, event_kind
        HAVING COUNT(*) > 0
    ) t
    GROUP BY state_code, city_upper
),

events_county_by_kind AS (
    SELECT state_code, county_upper, jsonb_object_agg(event_kind, cnt) AS events_by_kind
    FROM (
        SELECT state_code, county_upper, 'meetings_with_transcript'::TEXT AS event_kind, events_count::INTEGER AS cnt
        FROM county_event_stats
        WHERE events_count > 0
        UNION ALL
        SELECT state_code, county_upper, event_kind, SUM(cnt)::INTEGER AS cnt
        FROM (
            SELECT state_code, place_key AS county_upper, event_kind, COUNT(*) AS cnt
            FROM other_events_geo
            WHERE grain = 'county' AND state_code IS NOT NULL AND place_key IS NOT NULL
            GROUP BY state_code, place_key, event_kind
            UNION ALL
            SELECT c2c.state_code, UPPER(c2c.primary_county) AS county_upper, oe.event_kind, COUNT(*) AS cnt
            FROM other_events_geo oe
            JOIN (
                SELECT DISTINCT ON (state_code, UPPER(city))
                    state_code, UPPER(city) AS city_upper, primary_county
                FROM city_to_county_map
                ORDER BY state_code, UPPER(city)
            ) c2c ON oe.place_key = c2c.city_upper AND oe.state_code = c2c.state_code
            WHERE oe.grain = 'city' AND oe.state_code IS NOT NULL AND oe.place_key IS NOT NULL
            GROUP BY c2c.state_code, UPPER(c2c.primary_county), oe.event_kind
        ) sub
        GROUP BY state_code, county_upper, event_kind
        HAVING SUM(cnt) > 0
    ) t
    GROUP BY state_code, county_upper
),

decision_stats AS (
    -- Count decisions by state and jurisdiction, split by grain.
    -- BUGFIX: previously read source('bronze','bronze_decisions') (an EMPTY table)
    -- and mapped to a city ONLY via bronze_events_localview, so any non-LocalView
    -- place (e.g. Tuscaloosa, whose meetings are on the YouTube/CivicSearch path)
    -- got 0 decisions. Repointed to ref('event_policy_decision'), the canonical
    -- promoted decisions mart that carries a real jurisdiction_id (FK to
    -- int_jurisdictions).
    --
    -- BUGFIX (count collapse): event_policy_decision.decision_id is a PER-EVENT
    -- ORDINAL (D001..D018), NOT unique, so COUNT(DISTINCT decision_id) collapsed
    -- ~3,787 national decisions to ~20. There is exactly one row per decision
    -- (PK event_policy_decision_id), so count with COUNT(*).
    --
    -- BUGFIX (county grain lost): county-jurisdiction decisions (~701) were keyed
    -- via normalize_place_key, which strips the trailing " County" word and tried
    -- to land them on a bare-city row that does not exist, so they vanished.
    -- We now split by grain (jurisdiction_type, which is perfectly consistent with
    -- the " County" name suffix): county-grain decisions key on the FULL county
    -- name (matching nonprofit_stats.county, e.g. "Bryan County") so they roll up
    -- to county rows; city/other-grain decisions key on the bare-city
    -- normalize_place_key so they roll up to city rows. State/national sum BOTH.
    SELECT
        d.state_code,
        CASE WHEN j.jurisdiction_type = 'county' THEN 'county' ELSE 'city' END AS grain,
        -- county grain: full county name (e.g. "Bryan County"); city grain: bare UPPER(city) key
        CASE
            WHEN j.jurisdiction_type = 'county' THEN j.name
            ELSE {{ normalize_place_key('j.name') }}
        END AS place_key,
        COUNT(*) as decisions_count
    FROM {{ ref('event_policy_decision') }} d
    JOIN {{ ref('int_jurisdictions') }} j ON d.jurisdiction_id = j.jurisdiction_id
    WHERE d.state_code IS NOT NULL
    GROUP BY
        d.state_code,
        CASE WHEN j.jurisdiction_type = 'county' THEN 'county' ELSE 'city' END,
        CASE
            WHEN j.jurisdiction_type = 'county' THEN j.name
            ELSE {{ normalize_place_key('j.name') }}
        END
),

-- Jurisdiction + school-district counts from the canonical jurisdiction list
-- (#291: the national/state rows were hardcoded 0 though the data exists).
-- jurisdictions_count = every Census geography in int_jurisdictions below the
-- state: counties, Census places (INCLUDING census-designated places, which
-- have no government of their own), county subdivisions and school districts.
-- It is a count of mapped geographies, not of governments (see #351).
-- school_districts_count = the school_district subset.
-- int_jurisdictions has one row per geography (geoid is tested unique/not null),
-- so COUNT(*) is exact and doesn't silently drop a NULL id.
jurisdiction_counts AS (
    SELECT
        state_code,
        COUNT(*) FILTER (WHERE jurisdiction_type <> 'state') AS jurisdictions_count,
        COUNT(*) FILTER (WHERE jurisdiction_type = 'school_district') AS school_districts_count,
        -- governments_count (#351 / #356): local governments, not Census
        -- geographies. Same FUNCSTAT gate for every type once bronze carries it:
        --   municipality / township / county → A/B/C
        --   school_district → A/B/C/E (TIGER marks active education agencies E)
        -- Independent cities are FUNCSTAT F in the county file and A as places,
        -- so they count once. Alaska census areas (S) and fictitious school
        -- districts (F) are excluded.
        COUNT(*) FILTER (
            WHERE (
                jurisdiction_type IN ('municipality', 'township', 'county')
                AND funcstat IN ('A', 'B', 'C')
            ) OR (
                jurisdiction_type = 'school_district'
                AND funcstat IN ('A', 'B', 'C', 'E')
            )
        ) AS governments_count
    FROM {{ ref('int_jurisdictions') }}
    WHERE state_code IS NOT NULL
    GROUP BY state_code
),

-- Trending causes aggregated by jurisdiction (from dbt intermediate model)
trending_causes_data AS (
    SELECT
        state_code,
        state,
        jurisdiction_name,
        jurisdiction_type,
        -- Build JSON array of trending causes for each jurisdiction
        jsonb_agg(
            jsonb_build_object(
                'cause', cause_category,
                'code', cause_code,
                'decision_count', decision_count,
                'topics', unique_topics,
                'most_recent', most_recent_decision::TEXT,
                'rank', cause_rank,
                'sample_headlines', sample_headlines
            ) ORDER BY cause_rank
        ) as trending_causes
    FROM {{ ref('int_trending_causes_by_jurisdiction') }}
    GROUP BY state_code, state, jurisdiction_name, jurisdiction_type
),

-- Aggregate trending causes by state (all cities in a state)
state_trending_causes AS (
    SELECT
        state_code,
        -- Aggregate all causes from all jurisdictions in the state
        jsonb_agg(
            jsonb_build_object(
                'cause', cause_category,
                'code', cause_code,
                'decision_count', decision_count,
                'jurisdiction', jurisdiction_name
            ) ORDER BY decision_count DESC
        ) as all_causes,
        -- Get top 10 most common causes across state
        (
            SELECT jsonb_agg(
                jsonb_build_object(
                    'cause', cause,
                    'decision_count', total_count,
                    'jurisdictions', jurisdictions
                ) ORDER BY total_count DESC
            )
            FROM (
                SELECT 
                    cause_category as cause,
                    SUM(decision_count) as total_count,
                    COUNT(DISTINCT jurisdiction_name) as jurisdictions
                FROM {{ ref('int_trending_causes_by_jurisdiction') }}
                WHERE state_code = tc.state_code
                GROUP BY cause_category
                ORDER BY total_count DESC
                LIMIT 10
            ) top_causes
        ) as trending_causes
    FROM {{ ref('int_trending_causes_by_jurisdiction') }} tc
    GROUP BY state_code
),

-- National trending causes (aggregate across all states)
national_trending_causes AS (
    SELECT
        jsonb_agg(
            jsonb_build_object(
                'cause', cause,
                'decision_count', total_count,
                'states', states
            ) ORDER BY total_count DESC
        ) as trending_causes
    FROM (
        SELECT 
            cause_category as cause,
            SUM(decision_count) as total_count,
            COUNT(DISTINCT state_code) as states
        FROM {{ ref('int_trending_causes_by_jurisdiction') }}
        GROUP BY cause_category
        ORDER BY total_count DESC
        LIMIT 10
    ) top_national_causes
),

-- National level stats
national_stats AS (
    SELECT
        'national' as level,
        -- Empty-string sentinels (#567): PRIMARY KEY columns cannot be NULL.
        -- Coarser levels use '' for finer-grain dimensions (not applicable).
        ''::VARCHAR(2) as state_code,
        NULL::VARCHAR(50) as state,
        ''::VARCHAR(100) as county,
        ''::VARCHAR(100) as city,
        
        COALESCE((SELECT SUM(jurisdictions_count) FROM jurisdiction_counts), 0)::INTEGER as jurisdictions_count,
        COALESCE((SELECT SUM(school_districts_count) FROM jurisdiction_counts), 0)::INTEGER as school_districts_count,
        COALESCE((SELECT SUM(governments_count) FROM jurisdiction_counts), 0)::INTEGER as governments_count,
        -- COALESCE every SUM to 0: an empty source set makes SUM() return NULL, which
        -- would violate the not_null grain test (a jurisdiction with zero of X reads 0, not NULL).
        COALESCE((SELECT SUM(nonprofits_count) FROM nonprofit_stats), 0)::INTEGER as nonprofits_count,
        COALESCE((SELECT COUNT(*) FROM transcript_events), 0)::INTEGER as events_count,
        COALESCE((SELECT COUNT(*) FROM {{ ref('bills') }}), 0)::INTEGER as bills_count,
        COALESCE((SELECT SUM(persons_count) FROM person_stats), 0)::INTEGER as persons_count,
        -- leaders_count = civic officials ONLY (contact_official), matching the
        -- search "Leaders" drilldown. The nonprofit board population is a disjoint
        -- id namespace and is exposed separately as nonprofit_leaders_count.
        COALESCE((SELECT SUM(officials_count) FROM leader_official_stats), 0)::INTEGER as leaders_count,
        -- #291: one DISTINCT over the whole bridge rather than a SUM of per-city
        -- distinct counts. NOTE: officer_person_uid is name + EIN, so this counts
        -- leadership positions (person-at-org pairs), not resolved people — officers
        -- are not yet resolved into mdm_person. It can exceed persons_count.
        -- The state rows drop bridge rows with no state_code and an org that moved
        -- states can appear in two, so the state rows need not sum to this figure.
        COALESCE((SELECT SUM(national_part) FROM leader_place_stats), 0)::INTEGER as nonprofit_leaders_count,
        COALESCE((SELECT SUM(decisions_count) FROM decision_stats), 0)::INTEGER as decisions_count,
        (SELECT SUM(total_revenue) FROM nonprofit_stats) as total_revenue,
        (SELECT SUM(total_assets) FROM nonprofit_stats) as total_assets,
        
        -- National trending causes
        (SELECT trending_causes FROM national_trending_causes LIMIT 1) as trending_causes,
        COALESCE((SELECT legislation_by_type FROM legislation_national_by_type LIMIT 1), '{}'::jsonb) as legislation_by_type,
        COALESCE((SELECT organizations_by_type FROM org_national_by_type LIMIT 1), '{}'::jsonb) as organizations_by_type,
        COALESCE((SELECT events_by_kind FROM events_national_by_kind LIMIT 1), '{}'::jsonb) as events_by_kind,
        CURRENT_TIMESTAMP as last_updated
),

-- State level stats
state_stats AS (
    SELECT
        'state' as level,
        nps.state_code,
        NULL::VARCHAR(50) as state,
        ''::VARCHAR(100) as county,
        ''::VARCHAR(100) as city,
        
        COALESCE((SELECT jurisdictions_count FROM jurisdiction_counts WHERE state_code = nps.state_code), 0)::INTEGER as jurisdictions_count,
        COALESCE((SELECT school_districts_count FROM jurisdiction_counts WHERE state_code = nps.state_code), 0)::INTEGER as school_districts_count,
        COALESCE((SELECT governments_count FROM jurisdiction_counts WHERE state_code = nps.state_code), 0)::INTEGER as governments_count,
        SUM(nps.nonprofits_count)::INTEGER as nonprofits_count,
        COALESCE((SELECT events_count FROM event_state_stats WHERE state_code = nps.state_code), 0)::INTEGER as events_count,
        COALESCE((SELECT bills_count FROM bill_stats WHERE state_code = nps.state_code), 0)::INTEGER as bills_count,
        COALESCE((SELECT SUM(persons_count) FROM person_stats WHERE state_code = nps.state_code), 0)::INTEGER as persons_count,
        -- leaders_count = civic officials ONLY (matches search drilldown);
        -- nonprofit board exposed separately as nonprofit_leaders_count.
        COALESCE((SELECT SUM(officials_count) FROM leader_official_stats WHERE state_code = nps.state_code), 0)::INTEGER as leaders_count,
        COALESCE((SELECT board_count FROM leader_board_state_stats WHERE state_code = nps.state_code), 0)::INTEGER as nonprofit_leaders_count,
        COALESCE((SELECT SUM(decisions_count) FROM decision_stats WHERE state_code = nps.state_code), 0)::INTEGER as decisions_count,
        SUM(nps.total_revenue) as total_revenue,
        SUM(nps.total_assets) as total_assets,
        
        -- State-level trending causes (aggregated from all jurisdictions in state)
        stc.trending_causes,
        COALESCE(lst.legislation_by_type, '{}'::jsonb) as legislation_by_type,
        COALESCE(ost.organizations_by_type, '{}'::jsonb) as organizations_by_type,
        COALESCE(est.events_by_kind, '{}'::jsonb) as events_by_kind,
        
        CURRENT_TIMESTAMP as last_updated
    FROM nonprofit_stats nps
    LEFT JOIN state_trending_causes stc ON nps.state_code = stc.state_code
    LEFT JOIN legislation_state_by_type lst ON nps.state_code = lst.state_code
    LEFT JOIN org_state_by_type ost ON nps.state_code = ost.state_code
    LEFT JOIN events_state_by_kind est ON nps.state_code = est.state_code
    GROUP BY
        nps.state_code,
        stc.trending_causes,
        lst.legislation_by_type,
        ost.organizations_by_type,
        est.events_by_kind
),

-- County level stats (FIX: Use pre-aggregated events!)
county_stats AS (
    SELECT
        'county' as level,
        nps.state_code,
        NULL::VARCHAR(50) as state,
        nps.county,
        ''::VARCHAR(100) as city,
        
        0 as jurisdictions_count,
        0 as school_districts_count,
        0 as governments_count,
        nps.nonprofits_count::INTEGER,
        COALESCE(ces.events_count, 0)::INTEGER as events_count,
        0 as bills_count,
        -- TODO: county persons/leaders need a city->county roll-up
        -- (mdm_person and the bridge have no county column).
        0 as persons_count,
        0 as leaders_count,
        0 as nonprofit_leaders_count,
        -- BUGFIX: county-grain decisions are now populated (was hardcoded 0/TODO).
        -- County-grain decision_stats keys on the full county name (e.g.
        -- "Bryan County"), matching nps.county (census_county_name carries the
        -- " County" suffix). persons/leaders remain a TODO (no county column upstream).
        COALESCE(cds.decisions_count, 0)::INTEGER as decisions_count,
        nps.total_revenue,
        nps.total_assets,

        -- County trending causes (aggregate from jurisdictions in this county)
        -- Note: We don't have county-level decisions, so this will be NULL for now
        NULL::JSONB as trending_causes,
        COALESCE(lct.legislation_by_type, '{}'::jsonb) as legislation_by_type,
        COALESCE(oct.organizations_by_type, '{}'::jsonb) as organizations_by_type,
        COALESCE(ect.events_by_kind, '{}'::jsonb) as events_by_kind,
        CURRENT_TIMESTAMP as last_updated
    FROM nonprofit_stats nps
    LEFT JOIN county_event_stats ces
        ON UPPER(nps.county) = ces.county_upper AND nps.state_code = ces.state_code
    LEFT JOIN (
        SELECT state_code, place_key AS county, SUM(decisions_count) AS decisions_count
        FROM decision_stats WHERE grain = 'county' GROUP BY state_code, place_key
    ) cds ON cds.state_code = nps.state_code AND cds.county = nps.county
    LEFT JOIN legislation_county_by_type lct
        ON UPPER(nps.county) = lct.county_upper AND nps.state_code = lct.state_code
    LEFT JOIN org_county_by_type oct
        ON UPPER(nps.county) = oct.county_upper AND nps.state_code = oct.state_code
    LEFT JOIN events_county_by_kind ect
        ON UPPER(nps.county) = ect.county_upper AND nps.state_code = ect.state_code
    WHERE nps.county IS NOT NULL
),

-- City-grain key set. BUGFIX: the city grain was previously anchored on
-- event_stats, so a city only got a row if it had localview events. Cities with
-- nonprofits/persons/leaders but no events (e.g. Tuscaloosa, AL — 740 nonprofits,
-- ~29k persons, 0 events) were dropped entirely, and the API then fell back to
-- statewide numbers. Anchor on the UNION of every city-grained metric instead so
-- a row exists whenever ANY metric is present. Keyed on UPPER(city) for a single
-- canonical grain across the differently-cased sources.
city_keys AS (
    SELECT state_code, UPPER(city) AS city_upper FROM nonprofit_city_stats WHERE city IS NOT NULL
    UNION
    SELECT state_code, city_upper FROM event_city_stats WHERE city_upper IS NOT NULL
    UNION
    SELECT state_code, UPPER(city_norm) AS city_upper FROM person_stats WHERE city_norm IS NOT NULL
    UNION
    SELECT state_code, place_key AS city_upper FROM decision_stats WHERE grain = 'city' AND place_key IS NOT NULL
    UNION
    SELECT state_code, UPPER(city_norm) AS city_upper FROM leader_board_stats WHERE city_norm IS NOT NULL
    UNION
    SELECT state_code, city_upper FROM legislation_city_by_type WHERE city_upper IS NOT NULL
),

-- City level stats (union-anchored). Each metric is re-aggregated to the
-- (state_code, UPPER(city)) grain inside its join so a single key cannot fan out
-- across differently-cased source rows, keeping every join strictly 1:1.
city_stats AS (
    SELECT
        'city' as level,
        ck.state_code,
        -- FIX: populate full state name alongside state_code (naming convention).
        {{ state_code_to_name('ck.state_code') }}::VARCHAR(50) as state,
        -- FIX: carry the city's primary county so the grain is genuinely
        -- (level, state_code, county, city) and distinct same-named places in
        -- different counties cannot merge into one row. COALESCE to '' so the
        -- composite PK (#567) stays NOT NULL when no county map row exists.
        COALESCE(c2c.primary_county, '')::VARCHAR(100) as county,
        INITCAP(ck.city_upper)::VARCHAR(100) as city,

        0 as jurisdictions_count,
        0 as school_districts_count,
        0 as governments_count,
        COALESCE(ncs.nonprofits_count, 0)::INTEGER as nonprofits_count,
        COALESCE(es.events_count, 0)::INTEGER as events_count,
        0 as bills_count,
        COALESCE(ps.persons_count, 0)::INTEGER as persons_count,
        -- leaders_count = civic officials ONLY (matches search drilldown);
        -- nonprofit board exposed separately as nonprofit_leaders_count.
        COALESCE(los.officials_count, 0)::INTEGER as leaders_count,
        COALESCE(lbs.board_count, 0)::INTEGER as nonprofit_leaders_count,
        COALESCE(ds.decisions_count, 0)::INTEGER as decisions_count,
        COALESCE(ncs.total_revenue, 0) as total_revenue,
        COALESCE(ncs.total_assets, 0) as total_assets,

        -- City-level trending causes (from jurisdiction-specific decisions)
        tcd.trending_causes,
        COALESCE(lci.legislation_by_type, '{}'::jsonb) as legislation_by_type,
        COALESCE(oci.organizations_by_type, '{}'::jsonb) as organizations_by_type,
        COALESCE(eci.events_by_kind, '{}'::jsonb) as events_by_kind,

        CURRENT_TIMESTAMP as last_updated
    FROM city_keys ck
    LEFT JOIN (
        SELECT DISTINCT ON (state_code, UPPER(city))
            state_code, UPPER(city) AS city_upper, primary_county
        FROM city_to_county_map
        ORDER BY state_code, UPPER(city)
    ) c2c ON c2c.state_code = ck.state_code AND c2c.city_upper = ck.city_upper
    LEFT JOIN (
        SELECT state_code, UPPER(city) AS city_upper,
               SUM(nonprofits_count) AS nonprofits_count,
               SUM(total_revenue) AS total_revenue,
               SUM(total_assets) AS total_assets
        FROM nonprofit_city_stats GROUP BY state_code, UPPER(city)
    ) ncs ON ncs.state_code = ck.state_code AND ncs.city_upper = ck.city_upper
    LEFT JOIN event_city_stats es
        ON es.state_code = ck.state_code AND es.city_upper = ck.city_upper
    LEFT JOIN legislation_city_by_type lci
        ON lci.state_code = ck.state_code AND lci.city_upper = ck.city_upper
    LEFT JOIN org_city_by_type oci
        ON oci.state_code = ck.state_code AND oci.city_upper = ck.city_upper
    LEFT JOIN events_city_by_kind eci
        ON eci.state_code = ck.state_code AND eci.city_upper = ck.city_upper
    LEFT JOIN (
        SELECT state_code, UPPER(city_norm) AS city_upper, SUM(persons_count) AS persons_count
        FROM person_stats GROUP BY state_code, UPPER(city_norm)
    ) ps ON ps.state_code = ck.state_code AND ps.city_upper = ck.city_upper
    LEFT JOIN (
        SELECT state_code, place_key AS city_upper, SUM(decisions_count) AS decisions_count
        FROM decision_stats WHERE grain = 'city' GROUP BY state_code, place_key
    ) ds ON ds.state_code = ck.state_code AND ds.city_upper = ck.city_upper
    LEFT JOIN (
        -- BUGFIX (officials key-mismatch): contact_official has no jurisdiction_id,
        -- and its `jurisdiction` text carries unit suffixes ("Tuscaloosa County",
        -- "Tuscaloosa Government") that never matched the bare-city key the city
        -- rows join on, stranding officials off the city row. Normalize the label
        -- to the same UPPER(city) key (strip trailing unit word) and re-sum so the
        -- officials land on the city grain.
        SELECT state_code, {{ normalize_place_key('jurisdiction') }} AS city_upper,
               SUM(officials_count) AS officials_count
        FROM leader_official_stats
        GROUP BY state_code, {{ normalize_place_key('jurisdiction') }}
    ) los ON los.state_code = ck.state_code AND los.city_upper = ck.city_upper
    LEFT JOIN (
        SELECT state_code, UPPER(city_norm) AS city_upper, SUM(board_count) AS board_count
        FROM leader_board_stats GROUP BY state_code, UPPER(city_norm)
    ) lbs ON lbs.state_code = ck.state_code AND lbs.city_upper = ck.city_upper
    LEFT JOIN (
        -- collapse same-named jurisdictions (multiple types) to one jsonb per city
        SELECT state_code, UPPER(jurisdiction_name) AS city_upper,
               (jsonb_agg(trending_causes ORDER BY jurisdiction_name))->0 AS trending_causes
        FROM trending_causes_data GROUP BY state_code, UPPER(jurisdiction_name)
    ) tcd ON tcd.state_code = ck.state_code AND tcd.city_upper = ck.city_upper
)

-- Combine all levels
SELECT * FROM national_stats
UNION ALL
SELECT * FROM state_stats
UNION ALL
SELECT * FROM county_stats
UNION ALL
SELECT * FROM city_stats
