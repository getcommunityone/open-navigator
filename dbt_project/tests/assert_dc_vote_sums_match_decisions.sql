/*
    Per state, the vote sums on data_center_meeting_position (the KPI tiles on /positions)
    must equal the sums over topic_decision's data center rows with both tallies recorded
    (the drill-down list on /vote-decisions). Fails if any state drifts (#1299).
*/

with pos as (
    select
        coalesce(nullif(state_code, ''), '')    as state_key,
        coalesce(sum(votes_for), 0)::bigint     as votes_for,
        coalesce(sum(votes_against), 0)::bigint as votes_against
    from {{ ref('data_center_meeting_position') }}
    where votes_for is not null
       or votes_against is not null
    group by 1
),

dec as (
    select
        coalesce(nullif(state_code, ''), '')    as state_key,
        coalesce(sum(votes_for), 0)::bigint     as votes_for,
        coalesce(sum(votes_against), 0)::bigint as votes_against
    from {{ ref('topic_decision') }}
    where topic_id = 100001  -- Data centers
      and votes_for is not null
      and votes_against is not null
    group by 1
)

select
    nullif(coalesce(p.state_key, d.state_key), '') as state_code,
    coalesce(p.votes_for, 0)                       as pos_votes_for,
    coalesce(d.votes_for, 0)                       as dec_votes_for,
    coalesce(p.votes_against, 0)                   as pos_votes_against,
    coalesce(d.votes_against, 0)                   as dec_votes_against
from pos as p
full outer join dec as d
    on d.state_key = p.state_key
where coalesce(p.votes_for, 0) <> coalesce(d.votes_for, 0)
   or coalesce(p.votes_against, 0) <> coalesce(d.votes_against, 0)
