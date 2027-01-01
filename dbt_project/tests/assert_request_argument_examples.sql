-- #6019: what each pattern in the request_argument seed must and must not find. The sentences are made up.
-- Returns the examples that disagree.
with example (argument_slug, objection_text, expected) as (
    values
        ('neighborhood_fit', 'the use is incompatible with the homes around it', true),
        ('neighborhood_fit', 'the plan would raise the cost of the work', false),
        ('traffic_parking', 'the street cannot take more traffic', true),
        ('traffic_parking', 'there is not enough parking for guests', true),
        ('traffic_parking', 'the new driveway is wider than the old one', false),
        ('traffic_parking', 'the owner could use the garage or covered parking instead', false),
        ('rules_plan', 'the sign violates the zoning code', true),
        ('no_hardship', 'the applicant did not show a hardship', true),
        ('noise', 'neighbors expect loud parties', true),
        ('density', 'the project is too dense for the block', true),
        ('safety', 'fire trucks could not turn around, which is unsafe', true),
        ('precedent', 'approval would set a precedent', true),
        ('drainage_sewer', 'runoff already floods the lots below', true),
        ('property_values', 'nearby property values would fall', true)
)

select e.argument_slug, e.objection_text, e.expected
from example as e
left join {{ ref('request_argument') }} as a on a.argument_slug = e.argument_slug
where (e.objection_text ~* a.pattern) is distinct from e.expected
