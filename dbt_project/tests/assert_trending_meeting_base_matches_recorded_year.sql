{{ config(severity='error', tags=['trending_terms', 'serving']) }}
-- #1752: int_trending_term__meeting must count the same recorded meetings per year as
-- recorded_meeting_year. A stale trending rebuild, or a catalog drift, fails this test
-- so nightly publish can stop. Returns one row per year that disagrees.
with trending as (
    select meeting_year, count(*)::integer as n
    from {{ ref('int_trending_term__meeting') }}
    group by meeting_year
),

recorded as (
    select meeting_year, sum(recorded_meetings)::integer as n
    from {{ ref('recorded_meeting_year') }}
    where meeting_year in (select meeting_year from trending)
    group by meeting_year
)

select
    coalesce(t.meeting_year, r.meeting_year) as meeting_year,
    t.n as trending_meetings,
    r.n as recorded_meetings
from trending as t
full outer join recorded as r on r.meeting_year = t.meeting_year
where t.n is distinct from r.n
