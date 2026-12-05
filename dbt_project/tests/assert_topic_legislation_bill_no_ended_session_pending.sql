-- Regression test (#1308): no pending or passed_chamber bill in topic_legislation_bill
-- may belong to a closed/superseded session or carry a chaptered enactment action.
select
    b.topic_id,
    b.bill_id,
    b.state_code,
    b.session,
    b.identifier,
    b.status,
    b.last_action_description
from {{ ref('topic_legislation_bill') }} b
left join {{ ref('int_bills__session_span') }} ss
       on ss.state_code = b.state_code
      and ss.session_identifier is not distinct from b.session
where b.status in ('pending', 'passed_chamber')
  and (
        coalesce(ss.is_closed, false)
     or exists (
            select 1
            from {{ ref('int_bills__session_span') }} later
            where later.state_code = b.state_code
              and not later.is_special
              and not coalesce(ss.is_special, false)
              and later.session_identifier is distinct from b.session
              and later.start_year > ss.start_year
        )
     or coalesce(b.last_action_description, '') ~* '(acts of assembly|\mchapter\s+[0-9]+|\mchap0*[0-9]+)'
  )
