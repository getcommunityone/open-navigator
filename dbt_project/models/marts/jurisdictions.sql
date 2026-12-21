{#
  GIN FTS index rationale (declared in `indexes`, #938): jurisdiction search (search_jurisdictions_pg
  in api/routes/search_postgres.py) ranks with
  ts_rank(to_tsvector('english', COALESCE(search_text, display_name)), query).
  Without a GIN index Postgres recomputes to_tsvector over all ~82k rows per
  query (seq scan). The index expression MUST match the API's tsvector
  expression exactly (COALESCE(search_text, display_name)) for the planner to
  use it. Mirrors the pattern in event.sql / event_documents.sql. This note
  lives in a Jinja comment, NOT a `--` SQL comment inside config(), which is
  invalid Jinja and breaks `dbt parse` for the whole project.
#}
{{
  config(
    materialized='table',
    tags=['gold', 'jurisdictions', 'api'],
    unique_key='jurisdiction_id',
    indexes=[
      {'columns': ['jurisdiction_id'], 'unique': True},
      {'columns': ['geoid'], 'type': 'btree'},
      {'columns': ['state_code'], 'type': 'btree'},
      {'columns': ['jurisdiction_type'], 'type': 'btree'},
      {'columns': ['governing_jurisdiction_id'], 'type': 'btree'},
      {'columns': ["to_tsvector('english', coalesce(search_text, display_name))"], 'type': 'gin'}
    ]
  )
}}

/*
public.jurisdictions - API-Ready Final Table

Single source of truth for jurisdiction data consumed by
api/routes/search_postgres.py (search_jurisdictions_pg) and the frontend
jurisdiction search.

Lineage note: rebuilt on the LIVE canonical pipeline
(intermediate.int_jurisdictions, 82,921 rows, built from the sharded
bronze.bronze_jurisdictions_* tables). The previous lineage
(source bronze_jurisdictions -> int_jurisdictions_clean ->
int_jurisdictions_linked) was dead in this warehouse: the single "master list"
table bronze.bronze_jurisdictions was never created here, only the shards.

One row per jurisdiction (per geoid). Enrichment joins are deduped so they do
not fan out the grain:
  - population  <- public.jurisdiction_acs.total_population (on geoid); for a town or township, which the ACS table
                   does not hold, the Census population estimate of its county subdivision
                   (bronze_census_subcounty_population, summary level 061, newest vintage; #4468)
  - website_url <- intermediate.int_jurisdiction_websites (best 1 per
                   jurisdiction_id, ranked by source quality)

jurisdiction_type is mapped to the values the API level filter expects
(level_mapping in search_postgres.py: city/county/town/village/
school_district/special_district/state). Census-native 'municipality' -> 'city'
and 'township' -> 'town'; the raw census type is kept as jurisdiction_category.
*/

WITH base AS (
    SELECT *
    FROM {{ ref('int_jurisdictions') }}
),

-- Quality filter: must have the essential identifiers + a valid geoid length
quality_filtered AS (
    SELECT *
    FROM base
    WHERE
        name IS NOT NULL
        AND state_code IS NOT NULL
        AND geoid IS NOT NULL
        AND jurisdiction_type IS NOT NULL
        AND (
            (jurisdiction_type = 'state'           AND length(geoid) = 2)
            OR (jurisdiction_type = 'county'        AND length(geoid) = 5)
            OR (jurisdiction_type = 'municipality'  AND length(geoid) = 7)
            OR (jurisdiction_type = 'school_district' AND length(geoid) = 7)
            OR (jurisdiction_type = 'township'      AND length(geoid) = 10)
        )
),

-- Best single website per jurisdiction (avoid fan-out; up to 136 rows/jurisdiction)
websites_ranked AS (
    SELECT
        jurisdiction_id,
        website_url,
        ROW_NUMBER() OVER (
            PARTITION BY jurisdiction_id
            ORDER BY
                CASE website_source
                    WHEN 'override'        THEN 1
                    WHEN 'gsa'             THEN 2
                    WHEN 'naco'            THEN 3
                    WHEN 'nces_directory'  THEN 4
                    WHEN 'league'          THEN 5
                    WHEN 'state_directory' THEN 6
                    WHEN 'uscm'            THEN 7
                    WHEN 'wikidata'        THEN 8
                    WHEN 'wikipedia'       THEN 9
                    WHEN 'owner_lookup'    THEN 10
                    WHEN 'census_cog'      THEN 11  -- #2872: fills gaps only
                    ELSE 99
                END,
                website_url
        ) AS rn
    FROM {{ ref('int_jurisdiction_websites') }}
    WHERE jurisdiction_id IS NOT NULL
      AND website_url IS NOT NULL
),

best_website AS (
    SELECT jurisdiction_id, website_url
    FROM websites_ranked
    WHERE rn = 1
),

-- #2577: a consolidated city-town (Census FUNCSTAT C township) inherits the same-named
-- municipality's website when it has none of its own (CT Bridgeport / Hartford town rows).
consolidated_town_website_ranked AS (
    SELECT
        t.jurisdiction_id,
        mw.website_url,
        row_number() OVER (
            PARTITION BY t.jurisdiction_id
            ORDER BY m.jurisdiction_id
        ) AS rn
    FROM {{ ref('int_jurisdictions') }} AS t
    INNER JOIN {{ ref('int_jurisdictions') }} AS m
        ON m.state_code = t.state_code
       AND m.jurisdiction_type = 'municipality'
       AND m.funcstat IN ('A', 'B', 'C')
       AND {{ normalize_jurisdiction_label_for_match('m.name') }}
           = {{ normalize_jurisdiction_label_for_match('t.name') }}
    INNER JOIN best_website AS mw
        ON mw.jurisdiction_id = m.jurisdiction_id
    WHERE t.jurisdiction_type = 'township'
      AND t.funcstat = 'C'
      AND NOT EXISTS (
          SELECT 1
          FROM best_website AS tw
          WHERE tw.jurisdiction_id = t.jurisdiction_id
      )
),

consolidated_town_website AS (
    SELECT jurisdiction_id, website_url
    FROM consolidated_town_website_ranked
    WHERE rn = 1
),

-- Population: ACS has multiple rows per geoid (geography_type place vs sduni,
-- multiple vintages). Dedupe to one row per geoid, latest vintage first.
acs_ranked AS (
    SELECT
        geoid,
        total_population,
        ROW_NUMBER() OVER (
            PARTITION BY geoid
            ORDER BY acs_vintage_year DESC,
                     CASE geography_type WHEN 'place' THEN 1 ELSE 2 END,
                     total_population DESC
        ) AS rn
    FROM {{ source('gold_runtime', 'jurisdiction_acs') }}
    WHERE geoid IS NOT NULL
),

-- #4468: towns and townships (county subdivisions, 10-digit geoid) are not in the ACS table; their population is the
-- Census Population Estimates Program figure for the newest vintage loaded.
town_population AS (
    SELECT p.geoid, p.population AS total_population
    FROM {{ source('bronze', 'bronze_census_subcounty_population') }} AS p
    WHERE p.sumlev = '061'
      AND p.vintage = (SELECT max(vintage) FROM {{ source('bronze', 'bronze_census_subcounty_population') }})
),

acs AS (
    SELECT geoid, total_population
    FROM acs_ranked
    WHERE rn = 1
),

-- #3073: Census of Governments 2022 independent vs dependent school districts.
-- Independent school districts (sheet = 'school_district', is_active) are separate governments
-- with elected boards and taxing power; dependent school systems (sheet = 'dependent_school_district')
-- are run by a county, city, township or state and are NOT separate governments.
-- Materialized once so stg_census__government_unit's window function is not evaluated three times.
census_school_units AS MATERIALIZED (
    SELECT
        state_code,
        sheet,
        is_active,
        regexp_replace(
            regexp_replace(
                regexp_replace(lower(btrim(unit_name)), '\([^)]*\)', ' ', 'g'),
                '\m(public|unified|unif|independent|indep|ind|community|comm|central|cent|consolidated|cons|consol|regional|reg|elementary|elem|secondary|sec|high|union|un|free|city|county|cnty|co|township|twp|common|joint|jnt|jt|rural|special|spec|local|exempted|village|borough|boro|area|municipal|muni|unit|grade|charter|school|schools|sch|district|districts|dist|disrict|system|systems|board|bd|of|education|ed|educ|dept|department|supt|division|div|parish|town|sd|isd|usd|csd|esd|hsd|ufsd|uhsd|cusd|ccsd|chsd|rsd|msad|rsu|su|no|num|number|the)\M',
                ' ', 'g'
            ),
            '[^a-z]+', '', 'g'
        ) AS name_key
    FROM {{ ref('stg_census__government_unit') }}
    WHERE sheet IN ('school_district', 'dependent_school_district')
      AND state_code IS NOT NULL
),

census_school_state AS (
    SELECT
        state_code,
        COUNT(*) FILTER (WHERE sheet = 'school_district' AND is_active)           AS indep_n,
        COUNT(*) FILTER (WHERE sheet = 'dependent_school_district' AND is_active) AS dep_n
    FROM census_school_units
    GROUP BY state_code
),

census_school_indep AS (
    SELECT DISTINCT state_code, name_key
    FROM census_school_units
    WHERE sheet = 'school_district'
      AND is_active
      AND name_key IS NOT NULL
      AND name_key <> ''
),

census_school_dep AS (
    SELECT DISTINCT state_code, name_key
    FROM census_school_units
    WHERE sheet = 'dependent_school_district'
      AND is_active
      AND name_key IS NOT NULL
      AND name_key <> ''
),

quality_filtered_keyed AS (
    SELECT
        q.*,
        CASE
            WHEN q.jurisdiction_type = 'school_district' THEN
                regexp_replace(
                    regexp_replace(
                        regexp_replace(lower(btrim(q.name)), '\([^)]*\)', ' ', 'g'),
                        '\m(public|unified|unif|independent|indep|ind|community|comm|central|cent|consolidated|cons|consol|regional|reg|elementary|elem|secondary|sec|high|union|un|free|city|county|cnty|co|township|twp|common|joint|jnt|jt|rural|special|spec|local|exempted|village|borough|boro|area|municipal|muni|unit|grade|charter|school|schools|sch|district|districts|dist|disrict|system|systems|board|bd|of|education|ed|educ|dept|department|supt|division|div|parish|town|sd|isd|usd|csd|esd|hsd|ufsd|uhsd|cusd|ccsd|chsd|rsd|msad|rsu|su|no|num|number|the)\M',
                        ' ', 'g'
                    ),
                    '[^a-z]+', '', 'g'
                )
        END AS sd_name_key
    FROM quality_filtered q
),

api_ready AS (
    SELECT
        j.jurisdiction_id,
        j.geoid,
        j.fips_code,
        j.ansicode,

        -- Display fields
        j.name,
        COALESCE(dn.display_name, j.name)::varchar AS display_name,  -- #2777 reviewed plain names

        -- API-facing type (matches level_mapping in search_postgres.py).
        -- search_jurisdictions_pg both filters its WHERE clause on and SELECTs
        -- `jurisdiction_type` (aliased to `type` in its own SELECT for output),
        -- so this single canonical column is all the API needs.
        CASE j.jurisdiction_type
            WHEN 'municipality' THEN 'city'
            WHEN 'township'     THEN 'town'
            ELSE j.jurisdiction_type
        END AS jurisdiction_type,
        -- Raw census classification preserved for provenance
        j.jurisdiction_type AS jurisdiction_category,

        -- Geographic hierarchy
        j.state_code,
        j.state AS state_name,
        -- A county's own name IS its county; no place->county crosswalk is
        -- available at scale (bronze_jurisdictions_place_county has only 66
        -- rows), so non-county jurisdictions have a NULL county_name.
        CASE
            WHEN j.jurisdiction_type = 'county' THEN j.name
            ELSE NULL
        END AS county_name,

        -- Demographics
        coalesce(a.total_population, tp.total_population)::bigint AS population,
        j.area_sq_miles,

        -- Location
        j.latitude,
        j.longitude,

        -- Links
        -- #2577: never serve a census-designated / statistical place URL (funcstat S). Consolidated
        -- city-towns (funcstat C townships) inherit the same-named city's site when they have none.
        CASE
            WHEN j.funcstat = 'S' THEN NULL
            ELSE coalesce(w.website_url, ctw.website_url)
        END AS website_url,

        -- #2577: a real government (Census FUNCSTAT A active, B/C consolidated). Census-designated
        -- places and statistical county subdivisions (S) have no government and no website, so
        -- website coverage counts only rows where this is true.
        -- #2777: a merged city-county's balance place (Nashville, Louisville) is the government's home.
        -- #2763: states are governments, and so are reviewed overrides Census doesn't mark active (DC).
        -- #3073: independent school districts (Census of Governments 2022 sheet='school_district')
        -- are governments; dependent school systems (sheet='dependent_school_district') and
        -- fictitious TIGER areas (FUNCSTAT F) are not separate governments.
        CASE
            WHEN go.jurisdiction_id IS NOT NULL THEN TRUE
            WHEN j.jurisdiction_type = 'school_district' THEN
                CASE
                    WHEN COALESCE(j.funcstat, 'E') = 'F' THEN FALSE
                    WHEN css.indep_n = 0 AND css.dep_n > 0 THEN FALSE
                    WHEN css.dep_n = 0 AND css.indep_n > 0 THEN TRUE
                    WHEN csi.name_key IS NOT NULL AND csd.name_key IS NULL THEN TRUE
                    WHEN csd.name_key IS NOT NULL AND csi.name_key IS NULL THEN FALSE
                    WHEN css.indep_n IS NOT NULL THEN (css.indep_n >= css.dep_n)
                    ELSE FALSE
                END
            ELSE
                COALESCE(j.funcstat IN ('A', 'B', 'C'), FALSE)
                OR ch.jurisdiction_id IS NOT NULL
                OR j.jurisdiction_type = 'state'
        END AS is_government,

        -- #3911: Census TIGER functional status and legal/statistical area code, passed through so serving rules
        -- (the hosted community site rule, #2754) can drop inactive (I) and fictitious (F) places.
        j.funcstat::varchar(1) AS funcstat,
        j.lsad::varchar(5) AS lsad,

        -- #2753: for a place with no government, the town, township or county that governs it
        -- (int_jurisdiction_governing_body). Null for governments, and where the governing body
        -- isn't in this table.
        gq.jurisdiction_id AS governing_jurisdiction_id,
        -- #2763: 'none' marks a county governed by its towns and the state (no governing body to point to).
        CASE WHEN gq.jurisdiction_id IS NOT NULL OR gb.governing_basis = 'none' THEN gb.governing_basis END
            AS governing_basis,

        -- Search blob: name + state + type (+ county when present)
        TRIM(
            CONCAT_WS(' ',
                dn.display_name,
                j.name,
                j.state,
                j.state_code,
                j.jurisdiction_type,
                CASE WHEN j.jurisdiction_type = 'county' THEN j.name ELSE NULL END
            )
        ) AS search_text,

        j.ingestion_date,
        j.transformed_at,
        CURRENT_TIMESTAMP AS published_at
    FROM quality_filtered_keyed j
    LEFT JOIN best_website w ON j.jurisdiction_id = w.jurisdiction_id
    LEFT JOIN consolidated_town_website ctw ON ctw.jurisdiction_id = j.jurisdiction_id
    LEFT JOIN {{ ref('int_jurisdiction_governing_body') }} gb ON gb.jurisdiction_id = j.jurisdiction_id
    LEFT JOIN quality_filtered gq ON gq.jurisdiction_id = gb.governing_jurisdiction_id
    LEFT JOIN {{ ref('jurisdiction_display_name_override') }} dn ON dn.jurisdiction_id = j.jurisdiction_id
    LEFT JOIN {{ ref('jurisdiction_government_override') }} go ON go.jurisdiction_id = j.jurisdiction_id
    LEFT JOIN (
        SELECT DISTINCT governing_jurisdiction_id AS jurisdiction_id
        FROM {{ ref('int_jurisdiction_governing_body') }}
        WHERE governing_basis = 'consolidated_city'
    ) ch ON ch.jurisdiction_id = j.jurisdiction_id
    LEFT JOIN census_school_state css
        ON j.jurisdiction_type = 'school_district' AND css.state_code = j.state_code
    LEFT JOIN census_school_indep csi
        ON j.jurisdiction_type = 'school_district'
       AND csi.state_code = j.state_code
       AND csi.name_key = j.sd_name_key
       AND j.sd_name_key <> ''
    LEFT JOIN census_school_dep csd
        ON j.jurisdiction_type = 'school_district'
       AND csd.state_code = j.state_code
       AND csd.name_key = j.sd_name_key
       AND j.sd_name_key <> ''
    LEFT JOIN acs a ON j.geoid = a.geoid
    LEFT JOIN town_population tp ON tp.geoid = j.geoid AND length(j.geoid) = 10
)

SELECT * FROM api_ready
