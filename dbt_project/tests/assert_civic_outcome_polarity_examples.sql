-- #4522: civic_outcome_polarity reads refused and negated approvals as refused, a mixed or no-vote outcome as neither,
-- and a plain approval as approved. Outcome wording from real AI readings. Returns the examples that disagree.
with example (outcome, expected) as (
    values
        ('Approved 7-0 with no opposition', 1),
        ('Adopted', 1),
        ('Approved (veto overridden)', 1),
        ('Disapproved', -1),
        ('Not accepted', -1),
        ('Not Approved', -1),
        ('Did not pass committee', -1),
        ('Failed to pass motion', -1),
        ('Consensus to not adopt the rule', -1),
        ('Denied', -1),
        ('Tabled', -1),
        ('Vetoed', -1),
        ('Motion failed; no action taken', -1),
        ('Deferred to future agenda; no vote recorded', -1),
        ('Motion to approve failed', 0),
        ('Amendment failed; original motion approved', 0),
        ('Approved in part, Denied in part', 0),
        ('Discussion, no formal vote taken on budget adoption', 0),
        ('Information presented, no formal vote taken.', 0),
        ('Recommended disapproval', 0),
        ('Recommended for approval', 0),
        ('Council member insisted on a more equitable approach', 0),
        (null, 0)
)

select outcome, expected, {{ civic_outcome_polarity('outcome') }} as polarity
from example
where {{ civic_outcome_polarity('outcome') }} <> expected
