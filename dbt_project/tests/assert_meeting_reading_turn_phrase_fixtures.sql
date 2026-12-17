{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- Fixtures for the place and business names a turn may show (#3357): the same macros meeting_reading_turn uses. The
-- strings live only here. The turns are a resident's, the allowlist is the real Alabama one and the phrases are what
-- int_meeting_reading_turn_phrase would hand over. A row returned is a served text that differs from the one wanted.

with {{ mr_state_allow_ctes() }},

al as (
    select names, words || array[{{ mr_civic_words() | map('tojson') | join(',') | replace('"', "'") }}]::text[] as words
    from state_allow
    where state_code = 'AL'
),

fixture(case_name, turn_text, phrase_alt, want) as (
    values
    ('place kept',              'We walk at River Run Park every day.',                  'River\s+Run\s+Park', 'We walk at River Run Park every day.'),
    ('without the phrase',      'We walk at River Run Park every day.',                  null,                 'We walk at [name] every day.'),
    ('opener before it',        'The River Run Park opened.',                            'River\s+Run\s+Park', 'The River Run Park opened.'),
    ('business with dots',      'I work for Thompson Homes, Inc. in town.',              'Thompson\s+Homes\,\s+Inc\.', 'I work for Thompson Homes, Inc. in town.'),
    -- the surname alone stays masked, beside the park and with or without a first name
    ('lone surname masked',     'My neighbor Johnson walks in Johnson Park with me.',    'Johnson\s+Park',     'My neighbor [name] walks in Johnson Park with me.'),
    ('full name masked',        'I told Bob Johnson about Johnson Park already.',        'Johnson\s+Park',     'I told [name] about Johnson Park already.'),
    -- the phrase inside a longer name is not the phrase
    ('longer name masked',      'I spoke to Bob Johnson Park about it.',                 'Johnson\s+Park',     'I spoke to [name] about it.'),
    ('name after it masked',    'We met at Johnson Park Pruitt about it.',               'Johnson\s+Park',     'We met at [name] about it.'),
    -- a person introduced by a name shaped like a place
    ('introduced masked',       'Hello, my neighbor Susan Park said no.',                'Susan\s+Park',       'Hello, my neighbor [name] said no.'),
    -- a home address on a street named like a place (made up)
    ('home address masked',     'Hello, I live at 9999 Fox Run Trail and I am against it.', 'Fox\s+Run\s+Trail',  'Hello, I live at 9999 [name] and I am against it.'),
    -- two phrases, put back in order
    ('two in order',            'From Mill Creek Plaza to River Run Park and back to Mill Creek Plaza.', 'Mill\s+Creek\s+Plaza|River\s+Run\s+Park', 'From Mill Creek Plaza to River Run Park and back to Mill Creek Plaza.')
),

hidden as materialized (
    select f.*, a.words, a.names, {{ mr_hide_phrases('f.turn_text', 'f.phrase_alt') }} as text_hidden
    from fixture as f cross join al as a
),

scanned as materialized (
    select
        h.*,
        {{ mr_turn_text_redact('h.text_hidden', 'false', 'h.words', 'array[]::text[]', 'h.names', "'Tuscaloosa City Council'") }} as text_scanned
    from hidden as h
),

served as (
    select s.case_name, s.want, {{ mr_show_phrases('s.text_scanned', 's.turn_text', 's.phrase_alt') }} as served
    from scanned as s
)

select case_name, want, served from served where served is distinct from want
