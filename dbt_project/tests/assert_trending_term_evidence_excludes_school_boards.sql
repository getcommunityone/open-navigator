{{ config(severity='error', tags=['trending_terms', 'serving', 'privacy']) }}
-- #1491: no trending_term_evidence row may come from a school-board meeting (by jurisdiction_type,
-- jurisdiction_name, or meeting_title — matching meeting_speaker_intro.sql; AGENTS.md: minors and
-- students). Returns offending evidence IDs without speaker names; passes at 0 rows.

select
    e.trending_term_evidence_id,
    e.term_key,
    e.video_id,
    e.jurisdiction_name,
    e.meeting_title
from {{ ref('trending_term_evidence') }} as e
left join {{ ref('int_trending_term__meeting') }} as m
    on m.video_id = e.video_id
where coalesce(m.is_school_board, false)
   or coalesce(m.jurisdiction_type, '') = 'school_district'
   or coalesce(e.jurisdiction_name, '') ~* '(school|\misd\M|\musd\M|board\s+of\s+ed)'
   or coalesce(e.meeting_title, '') ~* ('(schools?\s+board|school\s+district|school\s+committee|board\s+of\s+ed'
       || '|\mboe\M|\musd\M|\misd\M|board\s+of\s+trustees.*school|student)')
