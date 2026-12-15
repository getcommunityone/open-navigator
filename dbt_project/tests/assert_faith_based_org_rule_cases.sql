-- #2319: known positives and known false positives for the faith_based_org_rule seed (macro faith_based_flag).
-- Returns a row for every case whose flag or affiliation differs from what's expected; the test passes when empty.
with cases (resource_id, name, state_code, expect_flag, expect_affiliation) as (
    values
        ('p1', 'Catholic Charities of Central Texas', 'TX', true, 'Catholic Charities'),
        ('p2', 'The Salvation Army Family Store & Shelter', 'AL', true, 'The Salvation Army'),
        ('p3', 'St. Vincent de Paul Dining Room', 'CA', true, 'Society of St. Vincent de Paul'),
        ('p4', 'Jewish Family & Children''s Services', 'FL', true, 'Jewish Family Services'),
        ('p5', 'First Baptist Church Food Pantry', 'GA', true, null),
        ('p6', 'Hope Ministries', 'IN', true, null),
        ('p7', 'St. Mark''s Episcopal Church on Church St', 'NY', true, null),
        ('p8', 'Islamic Center Masjid Food Drive', 'MI', true, null),
        ('p9', 'St. Paul''s Parish Soup Kitchen', 'MA', true, null),
        ('p10', 'Union Gospel Mission', 'WA', true, null),
        ('p11', 'Church St. Louis Outreach', 'MO', true, null),
        ('n1', 'Mission St Food Pantry', 'CA', null::boolean, null),
        ('n2', 'Church Street Community Kitchen', 'VT', null, null),
        ('n3', 'Falls Church Housing Office', 'VA', null, null),
        ('n4', 'Orleans Parish Health Unit', 'LA', null, null),
        ('n5', 'Temple Ave Shelter', 'CA', null, null),
        ('n6', 'Mission Viejo Family Center', 'CA', null, null),
        ('n7', 'Churchill County Social Services', 'NV', null, null),
        ('n8', 'Grace House Shelter', 'OH', null, null),
        ('n9', 'Church Rd Health Center', 'PA', null, null),
        ('n10', 'Jefferson Parish Council on Aging', 'TX', null, null)
),

flagged as (
    {{ faith_based_flag('cases') }}
)

select c.*, f.is_faith_based, f.faith_affiliation, f.faith_basis
from cases as c
inner join flagged as f using (resource_id)
where f.is_faith_based is distinct from c.expect_flag
   or f.faith_affiliation is distinct from c.expect_affiliation
   or (f.is_faith_based and f.faith_basis is distinct from 'name_match')
