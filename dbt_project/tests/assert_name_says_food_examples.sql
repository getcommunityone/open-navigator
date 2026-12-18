-- #4281: names from the Feed America feed, with what name_says_food must say of each.
with examples (name, expected) as (
    values
        ('Trinity Cathedral Food Pantry', true),
        ('Simon House Pantry - Food Distribution Center', true),
        ('Loaves & Fishes', true),
        ('Sixth Mount Zion Baptist Church Soup Kitchen', true),
        ('Mobile Foodshare Sites - Cornerstone', true),
        ('Eastside Church Free Food Market', true),
        ('Meals on Wheels Quanah', true),
        ('Hospice Care Food Pantry', true),
        ('DaVita Tuscaloosa Dialysis', false),
        ('MANNA HOME HEALTH LLC', false),
        ('CSP VILLAGE APTS.', false),
        ('FOOD 4 LESS #359', false),
        ('Prime Foods Inc dba Subway 40829', false),
        ('Yoshinoya Japanese Kitchen', false),
        ('SUPERIOR GROCERS #307', false),
        ('LEE''S MERCED COMMUNITY FOOD MARKET', false),
        ('HARVEST HILLS APARTMENTS', false),
        ('First Baptist Church Center', false)
)
select name, expected
from examples
where {{ name_says_food('name') }} is distinct from expected
