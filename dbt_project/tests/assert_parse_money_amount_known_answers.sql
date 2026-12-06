-- #2091: dollar amounts with cents keep their decimal point. Known cases for
-- parse_money_amount (financial_items[].amount) and civic_cents_inflated_amount
-- (the int_civic__item_signals guard), including the six decisions from the issue.
-- Returns the cases that do not give the expected value. Passes when zero rows are returned.
with amount_cases(input, expected) as (
    values
        -- the six amounts from #2091, in each format the AI writes
        ('$258,559.25', 258559.25::numeric),
        ('258559.25', 258559.25),
        ('258,559,25', 258559.25),
        ('258.559,25', 258559.25),
        ('$103,263.05', 103263.05),
        ('103,263,05', 103263.05),
        ('$21,725.04', 21725.04),
        ('21,725,04', 21725.04),
        ('$12,798.40', 12798.40),
        ('12,798,40', 12798.40),
        ('$732.19', 732.19),
        ('732,19', 732.19),
        ('$460.35', 460.35),
        ('460,35', 460.35),
        -- whole dollars and thousands separators are unchanged
        ('1,279,840', 1279840),
        ('1.279.840', 1279840),
        ('$ 79,200', 79200),
        ('-4,500.50', -4500.50),
        ('1.234', 1.234),
        ('0', 0),
        -- free text and malformed groups are not a number
        ('1.2 to 1.3 million', null),
        ('TBD', null),
        ('1,2,3', null),
        ('12,34,567', null),
        ('', null),
        (null, null)
),

amount_failures as (
    select
        'parse_money_amount' as check_name,
        input,
        expected::text as expected,
        ({{ parse_money_amount('input') }})::text as actual
    from amount_cases
    where {{ parse_money_amount('input') }} is distinct from expected
),

cents_cases(amount, txt, expected) as (
    values
        (25855925::numeric, 'Council allocates $258,559.25 in CDBG-CV funds for festival street equipment.', true),
        (10326305, 'Street maintenance contract awarded for $103,263.05.', true),
        (2172504, 'Pickleball court fencing approved at a cost of $21,725.04.', true),
        (1279840, 'Change order of $12,798.40 for coliseum floor repair.', true),
        (73219, 'FY27 Sewer Rates Approved at $732.19 per unit', true),
        (-46035, 'Approve special event insurance of $460.35 for the Mayday Festival.', true),
        -- correct amounts, whole-dollar text and unrelated figures are left alone
        (258559.25, 'Council allocates $258,559.25 in CDBG-CV funds.', false),
        (100000, 'A $1,000.00 deposit and a $100,000 contract.', false),
        (73219, 'Sewer rates approved at $732.20 per unit', false),
        (73219, null, false)
),

cents_failures as (
    select
        'civic_cents_inflated_amount' as check_name,
        txt as input,
        expected::text as expected,
        ({{ civic_cents_inflated_amount('amount', 'txt') }})::text as actual
    from cents_cases
    where ({{ civic_cents_inflated_amount('amount', 'txt') }}) is distinct from expected
)

select * from amount_failures
union all
select * from cents_failures
