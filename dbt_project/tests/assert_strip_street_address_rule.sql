-- #1846: the strip rule on known cases (house numbers go, street names stay). Returns the cases that
-- do not give the expected text.
with cases(input, expected) as (
    values
        ('a dock project at 17 Constitution Road', 'a dock project at Constitution Road'),
        ('Variances for Property at 27 South 32nd Avenue', 'Variances for Property at South 32nd Avenue'),
        ('Board of Adjustment Variance Requests for 817 Canal Drive', 'Board of Adjustment Variance Requests for Canal Drive'),
        ('Historic Review Board Meeting on 21 East Main Street Improvements', 'Historic Review Board Meeting on East Main Street Improvements'),
        ('Zoning Board of Appeals Discusses Permits for 21 Putnam Road and 371', 'Zoning Board of Appeals Discusses Permits for Putnam Road'),
        ('City Council Public Hearing on Rezoning 605 East Main Street and 15', 'City Council Public Hearing on Rezoning East Main Street'),
        ('City Council Work Session on 700 Block Main Street Development Opportunity', 'City Council Work Session on Main Street Development Opportunity'),
        ('Hearing on the 100 block of Elm Street', 'Hearing on the Elm Street'),
        ('Permit for 55 Oak Avenue, Suite 200', 'Permit for Oak Avenue'),
        ('Permit for 55 Oak Avenue Unit 4B', 'Permit for Oak Avenue'),
        ('Permits for Putnam Road, 371', 'Permits for Putnam Road'),
        ('Council hears the Main Street repaving', 'Council hears the Main Street repaving'),
        ('Vote on Route 52 and City Hall roof', 'Vote on Route 52 and City Hall roof'),
        ('Highway 158 widening for 73.29 acres', 'Highway 158 widening for 73.29 acres'),
        ('Approved 3 items', 'Approved 3 items'),
        ('removing item 8A concerning 3316 East Olive Avenue', 'removing item 8A concerning East Olive Avenue'),
        ('fence at 15 W 383 61st Street.', 'fence at W 61st Street.'),
        ('Annexation 812 - 224 Olive Chapel Rd', 'Annexation Olive Chapel Rd'),
        ('City Council Meeting on June 2, 2026', 'City Council Meeting on June 2, 2026'),
        ('Rezoning on 1200 N Dr Martin Luther King Jr Blvd approved', 'Rezoning on N Dr Martin Luther King Jr Blvd approved')
)
select input, expected, {{ strip_street_address('input') }} as actual
from cases
where {{ strip_street_address('input') }} is distinct from expected
