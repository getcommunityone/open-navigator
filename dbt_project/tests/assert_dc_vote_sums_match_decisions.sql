/*
    Per state, the vote sums on data_center_meeting_position (the KPI tiles on /positions)
    must equal the sums over data_center_decision rows with both tallies recorded
    (the drill-down list on /vote-decisions). Fails if any state drifts (#1299).
*/

with pos as (
    select
        state_code,
        coalesce(sum(votes_for), 0)::bigint     as votes_for,
        coalesce(sum(votes_against), 0)::bigint as votes_against
    from {{ ref('data_center_meeting_position') }}
    where decisions_with_tally > 0
    group by state_code
),

dec as (
    select
        state_code,
        coalesce(sum(votes_for), 0)::bigint     as votes_for,
        coalesce(sum(votes_against), 0)::bigint as votes_against
    from {{ ref('data_center_decision') }}
    where votes_for is not null
      and votes_against is not null
    group by state_code
)

select
    coalesce(p.state_code, d.state_code) as state_code,
    coalesce(p.votes_for, 0)             as pos_votes_for,
    coalesce(d.votes_for, 0)             as dec_votes_for,
    coalesce(p.votes_against, 0)         as pos_votes_against,
    coalesce(d.votes_against, 0)         as dec_votes_against
from pos as p
full outer join dec as d
    on coalesce(d.state_code, '') = coalesce(p.state_code, '')
where coalesce(p.votes_for, 0) <> coalesce(d.votes_for, 0)
   or coalesce(p.votes_against, 0) <> coalesce(d.votes_against, 0)
