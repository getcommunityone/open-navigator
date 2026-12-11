{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- Fixtures for the quote name filter (#3085): an ALLOWLIST rule, so a name the patterns never imagined is held back
-- too. Every capitalised word must be safe (I, a sentence opener before a lower-case word, or on the allowlist built
-- from our own data: the state's government names, US state names, the meeting's body words and the civic list in
-- macros/meeting_reading_name_filter.sql), and a run of capitalised words must be proven a place or body.
-- The strings live only in this test; they are never served. The allowlist is the real Alabama one, the meeting's body
-- is "Tuscaloosa City Council". A row returned is a leak (a held-back case that was served, or served text that still
-- holds the name) or a plain civic quote that was held back wrongly.
-- Heard private names for the fixtures: Jane Doe and Maria Del Rio (the optional heard-name cut).

with {{ mr_state_allow_ctes() }},

al as (
    select
        names,
        words || array[{{ mr_civic_words() | map('tojson') | join(',') | replace('"', "'") }}]::text[]
              || array['tuscaloosa']::text[] as words
    from state_allow
    where state_code = 'AL'
),

fixture(case_name, quote, must_not_contain, must_be_served) as (
    values
    -- every leak the three reviews of PR #3115 found, plus the earlier shapes: held back (or served with no name)
    ('intro',                  'My name is Jane Doe and I oppose this.',              'Doe',     false),
    ('no punctuation',         'Jane Doe I live on Elm Street and I oppose it',       'Doe',     false),
    ('dash',                   'Jane Doe - 12 Oak Street - I oppose it.',             'Doe',     false),
    ('middle name',            'I''m Jane Marie Doe and I oppose this.',              'Doe',     false),
    ('suffix',                 'My name is John Smith Jr and I support this.',        'Smith',   false),
    ('title',                  'Good evening, Dr. Jane Doe, I oppose this.',          'Doe',     false),
    ('possessive',             'Jane Doe''s house is next to the site.',              'Doe',     false),
    ('heard lower case',       'thanks, jane doe here, i am against it',              'doe',     true),
    ('heard surname alone',    'As Doe said, the water is bad.',                      'Doe',     false),
    ('relation',               'My neighbor Bob Jones hates the noise.',              'Jones',   false),
    ('child',                  'My son Tim Jones goes to the school.',                'Jones',   false),
    ('spelled',                'That is spelled J-A-N-E D-O-E.',                      'D-O-E',   false),
    ('unheard pair',           'Then Randall Pruitt told me it was fine.',            'Pruitt',  false),
    ('unheard no punctuation', 'Randall Pruitt I live on Elm Street and I oppose it', 'Pruitt',  false),
    ('unheard dash',           'Randall Pruitt - 12 Oak Street - I oppose it.',       'Pruitt',  false),
    ('unheard middle name',    'I''m Randall Marie Pruitt and I oppose this.',        'Pruitt',  false),
    ('unheard title',          'Good evening, Dr. Randall Pruitt, I oppose this.',    'Pruitt',  false),
    ('unheard possessive',     'Randall Pruitt''s house is next to the site.',        'Pruitt',  false),
    ('unheard middle initial', 'My name is Randall P. Pruitt and I oppose it.',       'Pruitt',  false),
    ('opening name comma',     'Pruitt, my house is next to the site.',               'Pruitt',  false),
    ('surname-like Park',      'Then Corin Park told me it was fine.',                'Park',    false),
    ('surname-like Church',    'I talked to Mary Church about it.',                   'Church',  false),
    ('surname-like Lane',      'Tess Lane, [address removed], I oppose it.',          'Lane',    false),
    ('Jane Montgomery',        'I talked to Jane Montgomery about it.',               'Jane',    false),
    ('given name plus place',  'I talked to Mary Washington about it.',               'Mary',    false),
    ('month first name',       'Then June Park told me it was fine.',                 'Park',    false),
    ('filler first name',      'Then Will Hall told me it was fine.',                 'Hall',    false),
    ('state first name',       'Then Georgia Lane told me it was fine.',              'Lane',    false),
    ('state first name 2',     'Then Virginia Hall told me it was fine.',             'Hall',    false),
    ('middle initial Park',    'Then Corin J. Park told me it was fine.',             'Park',    false),
    ('middle name Church',     'Then Mary Ann Church told me it was fine.',           'Church',  false),
    ('title Park',             'Then Mr Corin Park told me it was fine.',             'Park',    false),
    ('state + state',          'I talked to Virginia Washington about it.',           'Virginia', false),
    ('month + state',          'I talked to June Washington about it.',               'June',    false),
    ('month + direction',      'I talked to April West about it.',                    'April',   false),
    ('state + direction',      'I talked to Georgia West yesterday.',                 'Georgia', false),
    ('month + direction 2',    'I talked to August North about it.',                  'August',  false),
    ('filler + filler',        'I talked to Will Strong about it.',                   'Strong',  false),
    ('month + filler',         'I talked to May Small about it.',                     'Small',   false),
    ('month middle name',      'I talked to Mary June Park about it.',                'Park',    false),
    ('month middle name 2',    'I talked to Anna May Hall about it.',                 'Hall',    false),
    ('direction middle name',  'I met Mary West Park there.',                         'Park',    false),
    ('opener as filler',       'So Mary Ann Park told me it was fine.',               'Park',    false),
    ('opener as filler 2',     'Today Corin Lee Park spoke to us.',                   'Park',    false),
    ('opener as filler 3',     'Yes Mary Ann Church called me.',                      'Church',  false),
    ('state-name pair',        'I talked to Georgia Indiana about it.',               'Georgia', false),
    ('place of worship',       'We met at First Baptist Church last week.',           'Baptist', false),
    -- plain civic quotes with no proper name: kept
    ('place kept',             'The Tuscaloosa County Commission should wait.',       'zzz',     true),
    ('body kept',              'The Tuscaloosa City Council should wait.',            'zzz',     true),
    ('company kept',           'I am against the Amazon data center.',                'zzz',     true),
    ('utility kept',           'Alabama Power should pay for it.',                    'zzz',     true),
    ('flock kept',             'Flock cameras are a problem and I oppose them.',      'zzz',     true),
    ('greeting kept',          'Good evening, Mayor and Council. I oppose this.',     'zzz',     true),
    ('plain kept',             'Yes, the water and the noise worry me. I live near it.', 'zzz', true),
    ('opener kept',            'Thank you. We need a vote before the Planning Commission acts.', 'zzz', true),
    ('state kept',             'People in Alabama deserve a say.',                    'zzz',     true),
    ('i contractions kept',    'I''m worried and I''ve read it. I''ll be back.',      'zzz',     true),
    ('road kept',              'Traffic on Highway 82 near the data center is bad.',  'zzz',     true)
),

heard as (
    select
        'Jane\s+(?:[[:alpha:]]\.?\s+)?Doe|Maria\s+(?:[[:alpha:]]\.?\s+)?Rio|Jane\s+Marie\s+Doe' as full_alt,
        'Doe|Rio' as sur_alt
),

run as (
    select
        f.*,
        {{ mr_cut_heard_names(mr_scrub('f.quote'), 'h.full_alt', 'h.sur_alt') }} as cut_text,
        a.words, a.names
    from fixture as f cross join heard as h cross join al as a
),

judged as (
    select
        r.*,
        {{ mr_unsafe_capitals('r.cut_text', 'r.words', 'r.names', "'Tuscaloosa City Council'") }} as unsafe
    from run as r
)

select case_name, cut_text, unsafe
from judged
where (not unsafe and cut_text ilike '%' || must_not_contain || '%' and must_not_contain <> 'zzz')
   or (unsafe and must_be_served)
   or (not unsafe and not must_be_served)

union all

-- the official heard-name cut: a resident the chair called by name is cut, the official's own words stay
select 'official heard-name cut' as case_name, c.cut_text, false as unsafe
from (
    select {{ mr_cut_heard_names("'Next up, Jane Doe. Thank you for coming.'", "'Jane\\s+Doe'", "'Doe'") }} as cut_text
) as c
where c.cut_text not like '%Jane D.%' or c.cut_text like '%Doe%'
