-- #4319: known positives of every faith, and known false positives, for macro place_of_worship_flag.
-- Returns a row for every case whose flag differs from what's expected; passes when empty.
with cases (resource_id, name, state_code, expect_flag) as (
    values
        ('p1', 'Grace Church Food Pantry', 'AL', true),
        ('p2', 'Islamic Center of Pittsburgh', 'PA', true),
        ('p3', 'Masjid Ar-Rayhan', 'CA', true),
        ('p4', 'Central Synagogue', 'NY', true),
        ('p5', 'Free Fresh Food Pantry of Temple Israel', 'MI', true),
        ('p6', 'Gurdwara Sikh Sangat Mobile', 'NY', true),
        ('p7', 'Sri Durga Mandir Multicultural Community Center', 'CA', true),
        ('p8', 'Canterbury Episcopal Chapel', 'AL', true),
        ('p9', 'Church St. Louis Outreach', 'MO', true),
        ('p10', 'Iglesia Monte Horeb', 'TX', true),
        ('n1', 'Church Street Community Kitchen', 'VT', null::boolean),
        ('n2', 'Falls Church Housing Office', 'VA', null),
        ('n3', 'Orleans Parish Health Unit', 'LA', null),
        ('n4', 'Temple Community Clinic', 'TX', null),
        ('n5', 'Chapel Hill Food Bank', 'NC', null),
        ('n6', 'Catholic Charities of Central Texas', 'TX', null),
        ('n7', 'Associated Churches Council', 'IN', null),
        ('n8', 'Cathedral Townhouse', 'TX', null),
        ('n9', 'Hope House', 'AL', null),
        ('n10', 'CHS Catons Chapel Elementary School Clinic', 'TN', null),
        ('n11', 'Langston Chapel Schools', 'GA', null)
),

flagged as (
    {{ place_of_worship_flag('cases') }}
)

select c.*, f.is_place_of_worship
from cases as c
inner join flagged as f on f.resource_id = c.resource_id
where f.is_place_of_worship is distinct from c.expect_flag
