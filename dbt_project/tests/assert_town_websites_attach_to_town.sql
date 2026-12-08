-- #2577: a New England town's website lands on the town (an active county subdivision), not on
-- the same-name census-designated place. Lexington, MA (lexingtonma.gov) is the reference case.
-- Fails when the active town has no website row, or when a statistical place still holds it.
WITH town AS (
    SELECT jurisdiction_id
    FROM {{ ref('int_jurisdictions') }}
    WHERE state_code = 'MA'
      AND name = 'Lexington'
      AND jurisdiction_type = 'township'
      AND funcstat = 'A'
),

town_sites AS (
    SELECT w.domain_name
    FROM {{ ref('int_jurisdiction_websites') }} w
    JOIN town t ON t.jurisdiction_id = w.jurisdiction_id
)

SELECT 'Lexington, MA town has no website' AS failure
FROM town
WHERE NOT EXISTS (SELECT 1 FROM town_sites)

UNION ALL

SELECT 'lexingtonma.gov is on a statistical place: ' || w.jurisdiction_id
FROM {{ ref('int_jurisdiction_websites') }} w
JOIN {{ ref('int_jurisdictions') }} j ON j.jurisdiction_id = w.jurisdiction_id
WHERE lower(w.domain_name) LIKE '%lexingtonma.gov'
  AND j.funcstat = 'S'
