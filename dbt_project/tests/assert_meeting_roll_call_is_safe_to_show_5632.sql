-- #5632 (AGENTS.md, "Content safety"): the words that keep an item off the page catch what they should and leave civic
-- items alone, and no served vote has one of them or a street address with its house number. Returns a row per failure.
with

sample (title, held_back) as (
    values
        ('Resolution on obscene material at a test shop', true),
        ('Settlement of a sexual assault claim', true),
        ('Appeal of the expulsion of a test pupil', true),
        ('Agreement about a juvenile detention case', true),
        ('Ordinance on where sexually oriented businesses may open', false),
        ('Opioid settlement funds for a suicide prevention line', true),
        ('Grapeseed Road water main contract', false),
        ('Funding for youth sports fields', false),
        ('Rezoning 4 acres from residential to commercial', false)
)

select 'sample: ' || title as problem
from sample
where (title ~* '{{ not_for_a_general_audience_regex() }}') <> held_back

union all

select 'served: ' || roll_call_item_id
from {{ ref('meeting_roll_call_item') }}
where item_title ~* '{{ not_for_a_general_audience_regex() }}'
