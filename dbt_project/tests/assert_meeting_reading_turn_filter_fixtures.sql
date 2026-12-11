{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- Fixtures for the speaker-turn transcript filter (#3090 part 2), the SQL meeting_reading_turn serves
-- (macros/meeting_reading_turn_filter.sql over the quote name filter, #3085). The strings live only in this test; they
-- are never served. The allowlist is the real Alabama one, the meeting's body is "Tuscaloosa City Council", the roster
-- and heard official names are Sam Smith. Heard private names: Jane Doe.
-- A row returned is a leak (a held-back turn that would be served, served text that still holds the name, a private
-- speaker shown by full name), a plain civic turn held back wrongly, or a role mapped wrongly. Since #3191 the served
-- text is the redacted one: a turn that may not be served whole must come out redacted or held back, never unchanged.

with {{ mr_state_allow_ctes() }},

al as (
    select
        names,
        words || array[{{ mr_civic_words() | map('tojson') | join(',') | replace('"', "'") }}]::text[]
              || array['tuscaloosa']::text[] as words
    from state_allow
    where state_code = 'AL'
),

fixture(case_name, raw_role, heard_name, turn_text, must_not_contain, must_be_served, want_role, want_display) as (
    values
    -- a resident's turn: any full name is held back, whatever the role label says
    ('resident intro',          'public',   null,        'My name is Randall Pruitt and I oppose this.',    'Pruitt', false, 'public',   null),
    ('resident heard name',     'public',   'Jane Doe',  'My name is Jane Doe and I oppose this.',          'Doe',    false, 'public',   'Jane D.'),
    ('resident neighbour',      'public',   null,        'My neighbor Bob Jones hates the noise.',          'Jones',  false, 'public',   null),
    ('resident child',          'public',   null,        'My son Tim Jones goes to the school.',            'Jones',  false, 'public',   null),
    ('resident address',        'public',   null,        'I live at 12 Oak Street and I oppose it.',        'Oak',    true,  'public',   null),
    ('resident phone',          'public',   null,        'Call me at 205-555-1212 about it.',               '555',    true,  'public',   null),
    ('resident plain kept',     'public',   null,        'The water and the noise worry me. I live near it.', 'zzz', true,  'public',   null),
    ('resident body kept',      'public',   null,        'The Tuscaloosa City Council should wait.',        'zzz',    true,  'public',   null),
    -- roles Pass 2 wrote that are not official, staff, public or student are a private person ('unknown')
    ('dash role',               '-',        null,        'Then Randall Pruitt told me it was fine.',        'Pruitt', false, 'unknown',  null),
    ('diarization role',        'S3',       null,        'Then Randall Pruitt told me it was fine.',        'Pruitt', false, 'unknown',  null),
    ('reporter role',           'reporter', null,        'I am against the Amazon data center.',            'zzz',    true,  'unknown',  null),
    ('blank role',              null,       null,        'Alabama Power should pay for it.',                'zzz',    true,  'unknown',  null),
    ('student role',            'student',  null,        'I am in the tenth grade.',                        'zzz',    true,  'student',  null),
    -- an official's turn: roster and heard official names stay; any other full name is held back
    ('official roster kept',    'official', 'Sam Smith', 'Councilman Sam Smith said we should wait for the Planning Commission.', 'zzz', true, 'official', 'Sam S.'),
    ('official resident name',  'official', null,        'Thank you, Randall Pruitt, for coming tonight.',  'Pruitt', false, 'official', null),
    ('official cut heard name', 'official', null,        'Next up, Jane Doe will speak on the data center.', 'Doe',   true,  'official', null),
    ('official title surname',  'official', 'Mayor Smith', 'The Tuscaloosa City Council meets Tuesday.',    'zzz',    true,  'official', null),
    ('staff plain kept',        'Staff',    null,        'The item is on the agenda for the Planning Commission.', 'zzz', true, 'staff', null),
    -- spoken replies are no one's name; a name after one is still held back
    ('reply yeah kept',         'public',   null,        'Yeah, I did want to just clarify.',               'zzz',    true,  'public',   null),
    ('reply aye kept',          'official', null,        'Aye.',                                            'zzz',    true,  'official', null),
    ('reply second kept',       'official', null,        'Second.',                                         'zzz',    true,  'official', null),
    ('reply president kept',    'official', null,        'Thank you, Madam President.',                     'zzz',    true,  'official', null),
    ('reply then name',         'public',   null,        'Sure, Randall Pruitt can speak to that.',         'Pruitt', false, 'public',   null),
    ('president then name',     'official', null,        'President Alexander?',                            'Alexander', false, 'official', null),
    -- known gap of the allowlist rule (#3116): a lone word opening a sentence before a lower-case word is served. A lone
    -- surname is not a full name; a full name is still held back (above).
    ('lone opener served',      'public',   null,        'Pruitt told me it was fine.',                     'zzz',    true,  'public',   null),
    -- a turn with no text is held back (nothing to serve)
    ('empty turn',              'public',   null,        '   ',                                             'zzz',    false, 'public',   null)
),

heard as (
    select
        'Jane\s+(?:[[:alpha:]]\.?\s+)?Doe' as full_alt,
        'Doe' as sur_alt
),

run as (
    select
        f.*,
        {{ mr_turn_role('f.raw_role') }}                                                 as role,
        {{ mr_first_last('f.heard_name') }}                                              as display,
        {{ mr_cut_heard_names(mr_scrub('f.turn_text'), 'h.full_alt', 'h.sur_alt') }}     as cut_text,
        a.words,
        a.names,
        array['sam','smith','jane','a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z']::text[] as extra
    from fixture as f cross join heard as h cross join al as a
),

judged as (
    select
        r.*,
        (
            nullif(trim(coalesce(r.turn_text, '')), '') is null
            or {{ mr_turn_text_unsafe('r.cut_text', "r.role in ('official', 'staff')", 'r.words', 'r.extra', 'r.names', "'Tuscaloosa City Council'") }}
        ) as unsafe,
        -- the text the mart serves since #3191: the doubtful name words become "[name]" (null: held back whole)
        case when nullif(trim(coalesce(r.turn_text, '')), '') is not null then
            {{ mr_turn_text_redact('r.cut_text', "r.role in ('official', 'staff')", 'r.words', 'r.extra', 'r.names', "'Tuscaloosa City Council'") }}
        end as served,
        -- the mart passes official_words (safe words || official extras, built once per meeting): same result
        case when nullif(trim(coalesce(r.turn_text, '')), '') is not null then
            {{ mr_turn_text_redact('r.cut_text', "r.role in ('official', 'staff')", 'r.words', 'r.extra', 'r.names', "'Tuscaloosa City Council'", 'r.words || r.extra') }}
        end as served_mart
    from run as r
)

select case_name, cut_text, unsafe, role, display
from judged
where (not unsafe and cut_text ilike '%' || must_not_contain || '%' and must_not_contain <> 'zzz')
   or (served is not null and must_not_contain <> 'zzz' and served ilike '%' || must_not_contain || '%')
   or (must_be_served and served is distinct from cut_text)
   or served is distinct from served_mart
   or (not must_be_served and nullif(trim(coalesce(turn_text, '')), '') is not null and served is not distinct from cut_text)
   or (unsafe and must_be_served)
   or (not unsafe and not must_be_served)
   or role is distinct from want_role
   or display is distinct from want_display
