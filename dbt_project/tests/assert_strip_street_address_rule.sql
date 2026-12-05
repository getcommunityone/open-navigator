-- #1846: the strip rule on known cases. Returns the cases that do not give the expected text.
with cases(input, expected) as (
    values
        ('a dock project at 17 Constitution Road', 'a dock project'),
        ('Variances for Property at 27 South 32nd Avenue', 'Variances for Property'),
        ('Board of Adjustment Variance Requests for 817 Canal Drive', 'Board of Adjustment Variance Requests'),
        ('Rezoning of 73.29 acres near NC Highway 158', 'Rezoning of 73.29 acres near NC Highway 158'),
        ('Council hears the Main Street repaving', 'Council hears the Main Street repaving'),
        ('Vote on Route 52 and City Hall roof', 'Vote on Route 52 and City Hall roof'),
        ('Rezoning on 1200 N Dr Martin Luther King Jr Blvd approved', 'Rezoning approved')
)
select input, expected, {{ strip_street_address('input') }} as actual
from cases
where {{ strip_street_address('input') }} is distinct from expected
