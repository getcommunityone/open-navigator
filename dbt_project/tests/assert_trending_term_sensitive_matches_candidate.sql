{{ config(severity='error', tags=['trending_terms', 'serving', 'privacy']) }}
-- #1751: trending_term.is_sensitive must never lag behind int_trending_term__candidate.is_sensitive.
-- When the served mart is older than the candidate table, a newly marked sensitive term still has
-- is_sensitive = false in trending_term, which bypasses the API's speaker-stripping guard.
-- Returns offending (scope_code, term_key) rows; passes at 0 rows.

select
    t.trending_term_id,
    t.scope_code,
    t.term_key,
    t.term,
    t.is_sensitive as mart_is_sensitive,
    c.is_sensitive as candidate_is_sensitive
from {{ ref('trending_term') }} as t
inner join {{ ref('int_trending_term__candidate') }} as c
    on c.term_key = t.term_key
where c.is_sensitive
  and not t.is_sensitive
