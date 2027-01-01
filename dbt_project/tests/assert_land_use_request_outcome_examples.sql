-- #6019: a commission's recommendation counts as its decision both ways, and anything unfinished counts as neither.
-- Outcome wording from real AI readings. Returns the examples that disagree.
with example (outcome, expected) as (
    values
        ('Approved', 'approved'),
        ('Approved with stipulations', 'approved'),
        ('Adopted', 'approved'),
        ('Recommended for approval', 'approved'),
        ('Recommended for Approval', 'approved'),
        ('Denied', 'denied'),
        ('Denied (Recommendation to City Council)', 'denied'),
        ('Recommended for denial', 'denied'),
        ('Failed', 'denied'),
        ('Continued', null),
        ('Tabled for one week', null),
        ('Withdrawn', null),
        ('Introduced', null),
        ('Recommendation to Planning Commission with noted concerns', null)
)

select outcome, expected, {{ land_use_request_outcome('outcome') }} as outcome_code
from example
where {{ land_use_request_outcome('outcome') }} is distinct from expected
