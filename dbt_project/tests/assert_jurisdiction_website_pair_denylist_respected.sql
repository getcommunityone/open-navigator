-- #3656: a (jurisdiction, hostname) pair listed in the jurisdiction_website_pair_denylist seed must never be served,
-- neither as a candidate in int_jurisdiction_websites nor as jurisdictions.website_url. Delevan, NY was served the
-- Town of Yorkshire's site from its league directory row and its Wikipedia infobox.
-- Returns one row per offending pair; empty = pass.
WITH pd AS (
    SELECT btrim(jurisdiction_id) AS jurisdiction_id, lower(btrim(domain)) AS domain
    FROM {{ ref('jurisdiction_website_pair_denylist') }}
),

served AS (
    SELECT jurisdiction_id, website_url, 'int_jurisdiction_websites' AS relation
    FROM {{ ref('int_jurisdiction_websites') }}
    UNION ALL
    SELECT jurisdiction_id, website_url, 'jurisdictions' AS relation
    FROM {{ ref('jurisdictions') }}
    WHERE website_url IS NOT NULL
)

SELECT s.relation, s.jurisdiction_id, s.website_url
FROM served s
JOIN pd
  ON pd.jurisdiction_id = s.jurisdiction_id
 AND pd.domain = lower(substring(s.website_url FROM '^(?:[a-zA-Z][a-zA-Z0-9+.-]*://)?([^/:?#]+)'))
