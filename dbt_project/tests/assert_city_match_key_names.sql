-- The everyday name of cities the Census Bureau names after a joint city-county government (#5943). The API's
-- place_names() has the same cases in tests/test_api_official_contacts.py.
with c (given, wanted) as (
    values
        ('Nashville-Davidson metropolitan government (balance)', 'nashville'),
        ('Louisville/Jefferson County metro government (balance)', 'louisville'),
        ('Augusta-Richmond County consolidated government (balance)', 'augusta'),
        ('Athens-Clarke County unified government (balance)', 'athens'),
        ('Lexington-Fayette urban county', 'lexington'),
        ('Indianapolis city (balance)', 'indianapolis'),
        ('Macon-Bibb County', 'macon'),
        ('Anchorage municipality', 'anchorage'),
        ('Urban Honolulu', 'honolulu'),
        ('St. Paul', 'saint paul'),
        ('Saint Paul', 'saint paul'),
        ('Winston-Salem', 'winston salem'),
        ('Butte-Silver Bow (balance)', 'butte'),
        ('City of Raleigh', 'raleigh'),
        ('Miami-Dade County', 'miami dade')
)

select given, wanted, {{ city_match_key('given') }} as got
from c
where {{ city_match_key('given') }} is distinct from wanted
