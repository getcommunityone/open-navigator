{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- Fixtures for the quote name filter (#3085): one seeded string per leak shape in the PR #3080 final review plus the
-- usual introductions. The strings live only in this test; they are never served. A row returned is a case where a full
-- private name survived the filter (served text still holds the name) or a clean quote was held back wrongly.
-- Heard private names for the fixtures: Jane Doe and Maria Del Rio (the heard-name rules), the rest are caught by
-- the pattern rules or held back.

with fixture(case_name, quote, must_not_contain, must_be_served) as (
    values
    ('intro',                'My name is Jane Doe and I oppose this.',            'Doe',   true),
    ('no punctuation',       'Jane Doe I live on Elm Street and I oppose it',     'Doe',   true),
    ('dash',                 'Jane Doe - 12 Oak Street - I oppose it.',           'Doe',   true),
    ('middle name',          'I''m Jane Marie Doe and I oppose this.',            'Doe',   true),
    ('suffix',               'My name is John Smith Jr and I support this.',      'Smith', true),
    ('title',                'Good evening, Dr. Jane Doe, I oppose this.',        'Doe',   true),
    ('possessive',           'Jane Doe''s house is next to the site.',            'Doe',   true),
    ('heard lower case',     'thanks, jane doe here, i am against it',            'doe',   true),
    ('heard surname alone',  'As Doe said, the water is bad.',                    'Doe',   true),
    ('relation',             'My neighbor Bob Jones hates the noise.',            'Jones', true),
    ('child',                'My son Tim Jones goes to the school.',              'Jones', true),
    ('spelled',              'That is spelled J-A-N-E D-O-E.',                    'D-O-E', true),
    ('unknown pair held',    'Then Randall Pruitt told me it was fine.',          'Pruitt', false),
    ('place kept',           'The Tuscaloosa County Commission should wait.',     'zzz',   true)
),

heard as (
    select
        'Jane\s+(?:[[:alpha:]]\.?\s+)?Doe|Maria\s+(?:[[:alpha:]]\.?\s+)?Rio|Jane\s+Marie\s+Doe' as full_alt,
        'Doe|Rio' as sur_alt
),

run as (
    select
        f.*,
        {{ mr_cut_names(mr_scrub('f.quote'), 'h.full_alt', 'h.sur_alt') }} as cut_text,
        h.full_alt, h.sur_alt
    from fixture as f cross join heard as h
),

judged as (
    select
        r.*,
        {{ mr_unproven_run('r.cut_text', 'null::text', "'Tuscaloosa County Commission'") }} as unproven
    from run as r
)

select case_name, cut_text, unproven
from judged
where (not unproven and cut_text ilike '%' || must_not_contain || '%' and must_not_contain <> 'zzz')
   or (unproven and must_be_served)
   or (not unproven and not must_be_served)
