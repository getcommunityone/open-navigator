-- #2319, #3712: known positives, known false positives, and basis precedence for macro faith_based_flag
-- (source_category > irs_church_or_religious > name_match).
-- Returns a row for every case whose flag, affiliation or basis differs from what's expected; passes when empty.
with cases (
    resource_id,
    name,
    state_code,
    source_category,
    irs_is_religious,
    expect_flag,
    expect_affiliation,
    expect_basis
) as (
    values
        -- name_match positives (network & word rules)
        ('p1', 'Catholic Charities of Central Texas', 'TX', null::text, false, true, 'Catholic Charities', 'name_match'),
        ('p2', 'The Salvation Army Family Store & Shelter', 'AL', null, false, true, 'The Salvation Army', 'name_match'),
        ('p3', 'St. Vincent de Paul Dining Room', 'CA', null, false, true, 'Society of St. Vincent de Paul', 'name_match'),
        ('p4', 'Jewish Family & Children''s Services', 'FL', null, false, true, 'Jewish Family Services', 'name_match'),
        ('p5', 'First Baptist Church Food Pantry', 'GA', null, false, true, null, 'name_match'),
        ('p6', 'Hope Ministries', 'IN', null, false, true, null, 'name_match'),
        ('p7', 'St. Mark''s Episcopal Church on Church St', 'NY', null, false, true, null, 'name_match'),
        ('p8', 'Islamic Center Masjid Food Drive', 'MI', null, false, true, null, 'name_match'),
        ('p9', 'St. Paul''s Parish Soup Kitchen', 'MA', null, false, true, null, 'name_match'),
        ('p10', 'Union Gospel Mission', 'WA', null, false, true, null, 'name_match'),
        ('p11', 'Church St. Louis Outreach', 'MO', null, false, true, null, 'name_match'),
        -- source_category positives & precedence over irs_church_or_religious and name_match
        ('sc1', 'Grace House Shelter', 'OH', 'faith-based-shelter', false, true, null, 'source_category'),
        ('sc2', 'Mission of Hope', 'TN', 'church food-pantries', true, true, null, 'source_category'),
        ('sc3', 'Catholic Charities of Central Texas', 'TX', 'religious_organization', true, true, 'Catholic Charities', 'source_category'),
        -- irs_church_or_religious positives & precedence over name_match
        ('irs1', 'Grace House Shelter', 'OH', 'shelter', true, true, null, 'irs_church_or_religious'),
        ('irs2', 'Joy Junction', 'NM', null, true, true, null, 'irs_church_or_religious'),
        ('irs3', 'The Salvation Army Family Store & Shelter', 'AL', null, true, true, 'The Salvation Army', 'irs_church_or_religious'),
        -- known false positives stay null
        ('n1', 'Mission St Food Pantry', 'CA', 'food-pantries', false, null::boolean, null, null::text),
        ('n2', 'Church Street Community Kitchen', 'VT', null, false, null, null, null),
        ('n3', 'Falls Church Housing Office', 'VA', null, false, null, null, null),
        ('n4', 'Orleans Parish Health Unit', 'LA', null, false, null, null, null),
        ('n5', 'Temple Ave Shelter', 'CA', null, false, null, null, null),
        ('n6', 'Mission Viejo Family Center', 'CA', null, false, null, null, null),
        ('n7', 'Churchill County Social Services', 'NV', null, false, null, null, null),
        ('n8', 'Grace House Shelter', 'OH', null, false, null, null, null),
        ('n9', 'Church Rd Health Center', 'PA', null, false, null, null, null),
        ('n10', 'Jefferson Parish Council on Aging', 'TX', null, false, null, null, null)
),

flagged as (
    {{ faith_based_flag(
        'cases',
        source_category_col='source_category',
        irs_religious_col='irs_is_religious'
    ) }}
)

select c.*, f.is_faith_based, f.faith_affiliation, f.faith_basis
from cases as c
inner join flagged as f using (resource_id)
where f.is_faith_based is distinct from c.expect_flag
   or f.faith_affiliation is distinct from c.expect_affiliation
   or f.faith_basis is distinct from c.expect_basis
