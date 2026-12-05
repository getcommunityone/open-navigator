{{ config(severity='error', tags=['trending_terms', 'serving', 'privacy']) }}
-- #1751: a sensitive trending term is shown as counts only and must never tie a speaker's name
-- to an evidence excerpt (AGENTS.md, "Privacy and data ethics"). Checks both int_trending_term__candidate
-- and trending_term so a stale mart flag cannot hide a speaker leak.
-- Returns offending evidence IDs (without printing speaker_display_name); passes at 0 rows.

select
    e.trending_term_evidence_id,
    e.term_key,
    e.video_id,
    e.excerpt_source
from {{ ref('trending_term_evidence') }} as e
left join {{ ref('int_trending_term__candidate') }} as c
    on c.term_key = e.term_key
left join {{ ref('trending_term') }} as t
    on t.trending_term_id = e.national_trending_term_id
where e.speaker_display_name is not null
  and (coalesce(c.is_sensitive, false) or coalesce(t.is_sensitive, false))
