-- Known-answer test for #3504: normalize_jurisdiction_label_for_match uses single
-- backslashes so St. -> saint, leading "City of / Town of ...", and trailing
-- "city / town / county / parish" rules actually fire under standard_conforming_strings=on.
with cases(raw_label, expected) as (
    values
        ('City of Vader', 'vader'),
        ('Vader city', 'vader'),
        ('Tuscaloosa County', 'tuscaloosa'),
        ('St. Paul', 'saint paul'),
        ('Orleans Parish', 'orleans'),
        ('St. Clair County', 'saint clair'),
        ('Town of Sherborn', 'sherborn'),
        ('City of St. Louis', 'saint louis'),
        ('East Baton Rouge Parish', 'east baton rouge')
)
select
    raw_label,
    expected,
    {{ normalize_jurisdiction_label_for_match('raw_label') }} as actual
from cases
where {{ normalize_jurisdiction_label_for_match('raw_label') }} is distinct from expected
