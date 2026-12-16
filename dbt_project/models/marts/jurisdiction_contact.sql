{{
  config(
    materialized='table',
    on_schema_change='fail',
    contract={'enforced': true},
    tags=['marts', 'jurisdictions', 'contact', 'serving', 'api'],
    unique_key='jurisdiction_id',
    indexes=[
      {'columns': ['jurisdiction_id'], 'unique': True},
      {'columns': ['state_code'], 'type': 'btree'}
    ]
  )
}}

/*
public.jurisdiction_contact (#2481) - a place's general office ("city hall") phone and email.

GRAIN: one row per jurisdiction (PK jurisdiction_id, FK -> jurisdictions). A place with no phone and no email has no row.

Source: bronze.bronze_jurisdictions_municipalities_league (state municipal league city directories,
ingestion.leagueofcities). Read by GET /api/officials/contacts as `office_contact`.

League row -> jurisdiction match (strict; a wrong number is worse than none):
  1. census_geoid equals the geoid of one municipality or township in the same state;
  2. otherwise the league's normalized place name equals the normalized name of exactly ONE municipality or township
     in the state (exact match only, no prefix/fuzzy match, unlike the website matcher);
  3. a league row whose name matches two or more places in its state gets no row, and a place that two or more
     league rows resolve to gets no row (same name twice in one state yields no row).
The bronze `jurisdiction_id` is not used: it carries `m-{ST}-{geoid}` ids that are not warehouse ids.

as_of = the date the league page was read (league_state_extracted_at, else the bronze load date).
Phone and email are copied as the league lists them, trimmed; nothing is invented. An email that isn't an address (a site's
"[email protected]" placeholder) is null.
*/

WITH league AS (
    SELECT
        TRIM(l.row_key)                                              AS row_key,
        UPPER(TRIM(l.state_code))                                    AS state_code,
        -- "( ) 3203450180": a directory's empty area code brackets are dropped.
        NULLIF(REGEXP_REPLACE(TRIM(l.phone), '^\(\s*\)\s*', ''), '') AS phone,
        -- Only a real address: a site that hides its emails serves "[email protected]" in their place. It is never decoded.
        SUBSTRING(LOWER(TRIM(l.email)) FROM '^[^@\s\[\]]+@[^@\s\[\]]+\.[a-z]{2,}$') AS email,
        COALESCE(
            NULLIF(TRIM(l.source_url), ''),
            NULLIF(TRIM(l.league_profile_url), ''),
            NULLIF(TRIM(l.league_base_url), '')
        )                                                            AS source_url,
        NULLIF(TRIM(l.league_organization), '')                      AS source_name,
        COALESCE(l.league_state_extracted_at, l.ingestion_date)::date AS as_of,
        NULLIF(TRIM(l.census_geoid), '')                             AS census_geoid,
        {{ normalize_jurisdiction_label_for_match('l.municipality_name') }} AS name_norm
    FROM {{ source('bronze', 'bronze_jurisdictions_municipalities_league') }} l
    WHERE NULLIF(TRIM(l.phone), '') IS NOT NULL
       OR NULLIF(TRIM(l.email), '') IS NOT NULL
),

places AS (
    SELECT
        j.jurisdiction_id,
        j.state_code,
        j.geoid,
        {{ normalize_jurisdiction_label_for_match('j.name') }} AS name_norm
    FROM {{ ref('int_jurisdictions') }} j
    WHERE j.jurisdiction_type IN ('municipality', 'township')
),

by_geoid AS (
    SELECT l.row_key, MIN(p.jurisdiction_id) AS jurisdiction_id, COUNT(*) AS n
    FROM league l
    JOIN places p ON p.state_code = l.state_code AND p.geoid = l.census_geoid
    WHERE l.census_geoid IS NOT NULL
    GROUP BY l.row_key
),

by_name AS (
    SELECT l.row_key, MIN(p.jurisdiction_id) AS jurisdiction_id, COUNT(*) AS n
    FROM league l
    JOIN places p ON p.state_code = l.state_code AND p.name_norm = l.name_norm
    WHERE l.name_norm IS NOT NULL
    GROUP BY l.row_key
),

resolved AS (
    SELECT
        l.*,
        CASE
            WHEN g.row_key IS NOT NULL THEN CASE WHEN g.n = 1 THEN g.jurisdiction_id END
            WHEN nm.n = 1 THEN nm.jurisdiction_id
        END AS jurisdiction_id
    FROM league l
    LEFT JOIN by_geoid g ON g.row_key = l.row_key
    LEFT JOIN by_name nm ON nm.row_key = l.row_key
),

counted AS (
    -- A window function can't sit in WHERE, so count league rows per place here first.
    SELECT r.*, COUNT(*) OVER (PARTITION BY r.jurisdiction_id) AS rows_for_place
    FROM resolved r
    WHERE r.jurisdiction_id IS NOT NULL
),

unambiguous AS (
    SELECT c.*
    FROM counted c
    WHERE c.rows_for_place = 1
      AND (c.phone IS NOT NULL OR c.email IS NOT NULL)
)

SELECT
    j.jurisdiction_id::text   AS jurisdiction_id,
    j.state_code::text        AS state_code,
    j.state_name::text        AS state,
    u.phone::text             AS phone,
    u.email::text             AS email,
    u.source_url::text        AS source_url,
    u.source_name::text       AS source_name,
    u.as_of::date             AS as_of
FROM unambiguous u
JOIN {{ ref('jurisdictions') }} j ON j.jurisdiction_id = u.jurisdiction_id
