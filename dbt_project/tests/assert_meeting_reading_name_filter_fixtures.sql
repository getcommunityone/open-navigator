{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- Fixtures for the quote name filter (#3085): an ALLOWLIST rule, so a name the patterns never imagined is held back
-- too. Every capitalised word must be safe (I, a sentence opener before a lower-case word, or on the allowlist built
-- from our own data: the state's government names, US state names, the meeting's body words and the civic list in
-- macros/meeting_reading_name_filter.sql), and a run of capitalised words must be proven a place or body.
-- The strings live only in this test; they are never served. The allowlist is the real Alabama one, the meeting's body
-- is "Tuscaloosa City Council". A row returned is a leak (a held-back case that was served, or served text that still
-- holds the name) or a plain civic quote that was held back wrongly.
-- Heard private names for the fixtures: Jane Doe and Maria Del Rio (the optional heard-name cut).
--
-- Redaction (#3191): every case also runs the transcript-turn redaction (mr_turn_text_redact): its served text must not
-- hold the name either, and a quote that must be served whole must come out unchanged. The probe cases below (the 52
-- probe strings of the #3164 review, plus redaction cases) give the exact redacted text, or null when the text is held
-- back whole, and the name words that must appear in neither the served quote nor the redacted text.

with {{ mr_state_allow_ctes() }},

al as (
    select
        names,
        words || array[{{ mr_civic_words() | map('tojson') | join(',') | replace('"', "'") }}]::text[]
              || array['tuscaloosa']::text[] as words
    from state_allow
    where state_code = 'AL'
),

fixture(case_name, quote, must_not_contain, must_be_served, is_official) as (
    values
    -- every leak the three reviews of PR #3115 found, plus the earlier shapes: held back (or served with no name)
    ('intro',                  'My name is Jane Doe and I oppose this.',              'Doe',     false, false),
    ('no punctuation',         'Jane Doe I live on Elm Street and I oppose it',       'Doe',     false, false),
    ('dash',                   'Jane Doe - 12 Oak Street - I oppose it.',             'Doe',     false, false),
    ('middle name',            'I''m Jane Marie Doe and I oppose this.',              'Doe',     false, false),
    ('suffix',                 'My name is John Smith Jr and I support this.',        'Smith',   false, false),
    ('title',                  'Good evening, Dr. Jane Doe, I oppose this.',          'Doe',     false, false),
    ('possessive',             'Jane Doe''s house is next to the site.',              'Doe',     false, false),
    -- since #3191 a lower-case "i" means the casing can't be trusted, so the whole text is held back
    ('heard lower case',       'thanks, jane doe here, i am against it',              'doe',     false, false),
    ('heard surname alone',    'As Doe said, the water is bad.',                      'Doe',     false, false),
    ('relation',               'My neighbor Bob Jones hates the noise.',              'Jones',   false, false),
    ('child',                  'My son Tim Jones goes to the school.',                'Jones',   false, false),
    ('spelled',                'That is spelled J-A-N-E D-O-E.',                      'D-O-E',   false, false),
    ('unheard pair',           'Then Randall Pruitt told me it was fine.',            'Pruitt',  false, false),
    ('unheard no punctuation', 'Randall Pruitt I live on Elm Street and I oppose it', 'Pruitt',  false, false),
    ('unheard dash',           'Randall Pruitt - 12 Oak Street - I oppose it.',       'Pruitt',  false, false),
    ('unheard middle name',    'I''m Randall Marie Pruitt and I oppose this.',        'Pruitt',  false, false),
    ('unheard title',          'Good evening, Dr. Randall Pruitt, I oppose this.',    'Pruitt',  false, false),
    ('unheard possessive',     'Randall Pruitt''s house is next to the site.',        'Pruitt',  false, false),
    ('unheard middle initial', 'My name is Randall P. Pruitt and I oppose it.',       'Pruitt',  false, false),
    ('opening name comma',     'Pruitt, my house is next to the site.',               'Pruitt',  false, false),
    ('surname-like Park',      'Then Corin Park told me it was fine.',                'Park',    false, false),
    ('surname-like Church',    'I talked to Mary Church about it.',                   'Church',  false, false),
    ('surname-like Lane',      'Tess Lane, [address removed], I oppose it.',          'Lane',    false, false),
    ('Jane Montgomery',        'I talked to Jane Montgomery about it.',               'Jane',    false, false),
    ('given name plus place',  'I talked to Mary Washington about it.',               'Mary',    false, false),
    ('month first name',       'Then June Park told me it was fine.',                 'Park',    false, false),
    ('filler first name',      'Then Will Hall told me it was fine.',                 'Hall',    false, false),
    ('state first name',       'Then Georgia Lane told me it was fine.',              'Lane',    false, false),
    ('state first name 2',     'Then Virginia Hall told me it was fine.',             'Hall',    false, false),
    ('middle initial Park',    'Then Corin J. Park told me it was fine.',             'Park',    false, false),
    ('middle name Church',     'Then Mary Ann Church told me it was fine.',           'Church',  false, false),
    ('title Park',             'Then Mr Corin Park told me it was fine.',             'Park',    false, false),
    ('state + state',          'I talked to Virginia Washington about it.',           'Virginia', false, false),
    ('month + state',          'I talked to June Washington about it.',               'June',    false, false),
    ('month + direction',      'I talked to April West about it.',                    'April',   false, false),
    ('state + direction',      'I talked to Georgia West yesterday.',                 'Georgia', false, false),
    ('month + direction 2',    'I talked to August North about it.',                  'August',  false, false),
    ('filler + filler',        'I talked to Will Strong about it.',                   'Strong',  false, false),
    ('month + filler',         'I talked to May Small about it.',                     'Small',   false, false),
    ('month middle name',      'I talked to Mary June Park about it.',                'Park',    false, false),
    ('month middle name 2',    'I talked to Anna May Hall about it.',                 'Hall',    false, false),
    ('direction middle name',  'I met Mary West Park there.',                         'Park',    false, false),
    ('opener as filler',       'So Mary Ann Park told me it was fine.',               'Park',    false, false),
    ('opener as filler 2',     'Today Corin Lee Park spoke to us.',                   'Park',    false, false),
    ('opener as filler 3',     'Yes Mary Ann Church called me.',                      'Church',  false, false),
    ('state-name pair',        'I talked to Georgia Indiana about it.',               'Georgia', false, false),
    ('place of worship',       'We met at First Baptist Church last week.',           'Baptist', false, false),
    -- plain civic quotes with no proper name: kept
    ('place kept',             'The Tuscaloosa County Commission should wait.',       'zzz',     true, false),
    ('body kept',              'The Tuscaloosa City Council should wait.',            'zzz',     true, false),
    ('company kept',           'I am against the Amazon data center.',                'zzz',     true, false),
    ('utility kept',           'Alabama Power should pay for it.',                    'zzz',     true, false),
    ('flock kept',             'Flock cameras are a problem and I oppose them.',      'zzz',     true, false),
    ('greeting kept',          'Good evening, Mayor and Council. I oppose this.',     'zzz',     true, false),
    ('plain kept',             'Yes, the water and the noise worry me. I live near it.', 'zzz', true, false),
    ('opener kept',            'Thank you. We need a vote before the Planning Commission acts.', 'zzz', true, false),
    ('state kept',             'People in Alabama deserve a say.',                    'zzz',     true, false),
    ('i contractions kept',    'I''m worried and I''ve read it. I''ll be back.',      'zzz',     true, false),
    ('road kept',              'Traffic on Highway 82 near the data center is bad.',  'zzz',     true, false),
    -- #3116: topic acronyms and comma openers that held real quotes back; a name beside one is still held
    ('acronym kept',           'STRs and ALPR cameras need rules. The TIF is next.',  'zzz',     true, false),
    ('comma opener kept',      'Respectfully, we ask for a moratorium. Obviously, it waits.', 'zzz', true, false),
    ('acronym beside name',    'STR owner Randall Pruitt spoke for it.',              'Pruitt',  false, false),
    -- run proof is local and separators end a run (#3162, review of PR #3115 Findings 1 and 2)
    ('proof dash',             'My name is Margaret Allen - Tuscaloosa County resident and I oppose it.', 'Allen', false, false),
    ('proof em dash',          'My name is Margaret Allen — Tuscaloosa County and I oppose it.', 'Allen', false, false),
    ('proof en dash',          'My name is Margaret Allen – Tuscaloosa County and I oppose it.', 'Allen', false, false),
    ('proof bracket',          'My name is Kimberly Jones (District 4) and I oppose it.', 'Jones', false, false),
    ('proof digit',            'My name is Kimberly Jones District 4 and I oppose it.', 'Jones', false, false),
    ('proof no punctuation',   'thank you Henry Taylor County Commission needs to wait', 'Taylor', false, false),
    ('proof slash',            'Susan Webb / Tuscaloosa City Council should wait.', 'Webb', false, false),
    ('proof ampersand',        'Susan Webb & Tuscaloosa City Council should wait.', 'Webb', false, false),
    ('proof quote',            'I am Susan Webb "Tuscaloosa City Council" resident.', 'Webb', false, false),
    ('proof street surname',   'I talked to Margaret Street about it.', 'Margaret', false, false),
    ('proof city of',          'my name is Douglas Jackson City of Northport resident and I oppose it', 'Jackson', false, false),
    ('proof data center',      'Douglas Jackson Data Center plans are bad.', 'Jackson', false, false),
    ('proof state surname',    'My name is Susan Williams - Tuscaloosa County resident.', 'Williams', false, false),
    ('proof body after name',  'Margaret Allen District should wait.', 'Allen', false, false),
    ('proof comma control',    'My name is Margaret Allen, District 4, and I oppose it.', 'Allen', false, false),
    ('proof plain control',    'I talked to Douglas Jackson about it.', 'Jackson', false, false),
    -- review of #3164: an invisible space is a space, not a run end (Henry and Walker are both Alabama county names), and
    -- a resident's run of civic words alone still needs its proof word
    ('no-break space pair',    'My name is Henry' || chr(160) || 'Walker and I oppose it.', 'Walker', false, false),
    ('zero-width space pair',  'My name is Henry' || chr(8203) || ' Walker and I oppose it.', 'Walker', false, false),
    ('narrow nbsp pair',       'My name is Henry' || chr(8239) || 'Walker and I oppose it.', 'Walker', false, false),
    ('civic run no proof',     'I talked to Tesla Power about it.', 'Tesla', false, false),
    ('proof body kept',        'The Tuscaloosa City Council - and the County Commission - should wait.', 'zzz', true, false),
    ('proof body (4) kept',    'The Tuscaloosa County Commission (District 4) should wait.', 'zzz', true, false),
    -- dates, times and caption tags (#3187): a month, AM/PM or a bracketed sound tag inside a date, time or tag is not a
    -- name; a month in a person-name position, or with a name it could complete, still holds the quote back
    ('tag music kept',         '[Music]',                                             'zzz',     true, false),
    ('tag applause kept',      '[Applause]',                                          'zzz',     true, false),
    ('tag paren kept',         '(Laughter)',                                          'zzz',     true, false),
    ('tag lower kept',         '[inaudible]',                                         'zzz',     true, false),
    ('tag two words kept',     '[Speaking Spanish] Thank you.',                       'zzz',     true, false),
    ('tag then sentence kept', '[Music] Welcome everyone to the meeting.',            'zzz',     true, false),
    ('weekday month kept',     'Today is Tuesday, April 28th.',                       'zzz',     true, false),
    ('clock kept',             'The time is now 9:41 AM.',                            'zzz',     true, false),
    ('clock dots kept',        'The time is now 9:41 P.M. and we start.',             'zzz',     true, false),
    ('month day kept',         'We vote on May 5.',                                   'zzz',     true, false),
    ('month year kept',        'The plan was due in April 2026.',                     'zzz',     true, false),
    ('month opener kept',      'On May 5th, the council voted.',                      'zzz',     true, false),
    ('date lead kept',         'Since June 1st we have waited.',                      'zzz',     true, false),
    ('month ordinal kept',     'We met May first.',                                   'zzz',     true, false),
    ('weekday month end kept', 'We meet again Tuesday, April.',                       'zzz',     true, false),
    ('clock weekday kept',     'At 6 PM Tuesday we meet.',                            'zzz',     true, false),
    ('month first name',       'April Jones said it was fine.',                       'Jones',   false, false),
    ('month name after thanks', 'Thank you, May Smith.',                              'Smith',   false, false),
    ('month alone thanks',     'Thank you, April.',                                   'April',   false, false),
    ('month after given name', 'I talked to Florence May 5 times.',                   'May',     false, false),
    ('month after title',      'Mrs. May 5 times said no.',                           'May',     false, false),
    ('month after title Dr',   'Dr. April 5 said no.',                                'April',   false, false),
    ('month after surname-ish', 'Randall May 5 said no.',                             'Randall', false, false),
    ('weekday month name',     'On Friday May Washington spoke.',                     'May',     false, false),
    ('weekday month name 2',   'Tuesday April Walker spoke.',                         'April',   false, false),
    ('month name then year',   'June Park 2026 said it.',                             'Park',    false, false),
    ('middle month year',      'I met Mary June 2026.',                               'June',    false, false),
    ('date lead name',         'Since April Jones came, it is loud.',                 'Jones',   false, false),
    ('tag between names',      'Jane [Applause] Doe spoke.',                          'Doe',     false, false),
    ('tag between counties',   'Henry [Inaudible] Walker spoke.',                     'Walker',  false, false),
    ('tag with a name',        '[Randall Pruitt]',                                    'Pruitt',  false, false),
    ('tag word plus name',     '[Music Randall Pruitt]',                              'Pruitt',  false, false),
    -- review of #3187: a tag never makes the word before it a sentence opener, and a surname is never a tag word
    ('tag after first name',   'Jane (Inaudible) said it was fine.',                  'Jane',    false, false),
    ('tag after first name 2', 'Ruth [Laughter] said no.',                            'Ruth',    false, false),
    ('surname as tag word',    'Jane [Cross] said no.',                               'Cross',   false, false),
    ('surname as tag word 2',  'Mary (Music Cross) told us.',                         'Cross',   false, false),
    ('tag before date month',  'I talked to Florence [Applause] May 5 times.',        'May',     false, false),
    ('lead tag then name',     '[Music] Jane Doe said it.',                           'Doe',     false, false),
    ('tag before opener',      'Thank you. [Music] Pruitt said it.',                  'Pruitt',  false, false),
    ('tag joins county run',   'Henry [Music] Walker spoke.',                         'Walker',  false, false),
    ('tag then date then name', 'Since [Music] May 5 Jones said no.',                 'Jones',   false, false),
    ('surname as tag word 3',  'Ruth [Static] said no.',                              'Static',  false, false),
    ('clock then name',        'At 9 AM Washington said no.',                         'Washington', false, false),
    ('clock initials',         'Then A.M. Pruitt spoke.',                             'Pruitt',  false, false),
    -- official quotes: roster and heard official names stay (Sam Smith here); any other full name is held back
    ('official roster kept',   'Councilman Sam Smith said we should wait for the Planning Commission.', 'zzz', true, true),
    ('official resident name', 'Thank you, Randall Pruitt, for coming tonight.', 'Pruitt', false, true),
    ('official given+place',   'Thank you, Margaret Allen - Tuscaloosa County, for coming.', 'Allen', false, true),
    ('official cut name kept', 'Next up, Jane D. will speak on the data center.', 'zzz', true, true),
    ('official plain kept',    'The Tuscaloosa City Council meets Tuesday.', 'zzz', true, true),
    ('official no-break pair', 'Thank you Henry' || chr(160) || 'Walker for coming.', 'Walker', false, true),
    ('official civic run kept', 'Good Evening Mayor Sam Smith, we can start.', 'zzz', true, true),
    ('official date kept',     'Today is Tuesday, April 28th. The time is now 9:41 AM.', 'zzz', true, true),
    ('official month name',    'Thank you, April Jones, for coming.', 'Jones', false, true),
    ('official tag roster kept', 'Councilman Sam [Applause] Smith said we wait.', 'zzz', true, true),
    ('official tag resident',  'Thank you Sam [Applause] Pruitt for coming.', 'Pruitt', false, true)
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
        a.words
            || case when f.is_official
                    then array['sam','smith','jane','a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z']::text[]
                    else array[]::text[] end as words,
        a.names,
        a.words as base_words
    from fixture as f cross join heard as h cross join al as a
),

judged as (
    select
        r.*,
        {{ mr_unsafe_capitals('r.cut_text', 'r.words', 'r.names', "'Tuscaloosa City Council'", "case when r.is_official then array['sam','smith','jane','a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z']::text[] end") }} as unsafe,
        {{ mr_turn_text_redact('r.cut_text', 'r.is_official', 'r.base_words', "array['sam','smith','jane','a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z']::text[]", 'r.names', "'Tuscaloosa City Council'") }} as redacted
    from run as r
),

-- the probe strings of the #3164 review (scratchpad r3164/probe.sql, now here) and redaction cases (#3191). want is the
-- exact text the transcript serves (null: held back whole); must_not are name words neither the served quote nor the
-- served turn may hold. A lone surname after a title or opening a sentence ("Mrs. Madison said", "O'Neal said it
-- best") is the known lone-word gap (#3116): never a full name.
probe(case_name, quote, is_official, must_not, want) as (
    values
    ('p1 dash', 'My name is Margaret Allen - Tuscaloosa County resident', false, array['Margaret','Allen'], 'My name is [name] - Tuscaloosa County resident'),
    ('p2 bracket', 'Kimberly Jones (District 4)', false, array['Kimberly','Jones'], '[name] (District 4)'),
    ('p3 digit', 'Kimberly Jones District 4', false, array['Kimberly','Jones'], '[name] District 4'),
    ('p4 nopunct', 'thank you Henry Taylor County Commission needs to wait', false, array['Henry','Taylor'], 'thank you [name] County Commission needs to wait'),
    ('p5 slash', 'Susan Webb / Tuscaloosa City Council', false, array['Susan','Webb'], '[name] / Tuscaloosa City Council'),
    ('p6 street', 'I talked to Margaret Street about it', false, array['Margaret','Street'], 'I talked to [name] about it'),
    ('florence madison', 'I talked to Florence Madison about it.', false, array['Florence','Madison'], 'I talked to [name] about it.'),
    ('florence madison opener', 'Florence Madison here, I oppose it.', false, array['Florence','Madison'], '[name] here, I oppose it.'),
    ('ms florence madison', 'Thank you. Ms. Florence Madison spoke first.', false, array['Florence','Madison'], 'Thank you. Ms. [name] spoke first.'),
    ('mrs surname', 'Mrs. Madison said it was loud.', false, array[]::text[], 'Mrs. Madison said it was loud.'),
    ('henry lee', 'My name is Henry Lee and I oppose it.', false, array['Henry','Lee'], 'My name is [name] and I oppose it.'),
    ('reverse comma', 'Lee, Henry is my name and I oppose it.', false, array['Henry','Lee'], '[name], [name] is my name and I oppose it.'),
    ('reverse comma2', 'My name is Walker, Russell and I oppose it.', false, array['Walker','Russell'], 'My name is [name], [name] and I oppose it.'),
    ('mid initial A allow first', 'My name is Henry A. Lee and I oppose it.', false, array['Henry','Lee'], 'My name is [name] and I oppose it.'),
    ('mid initial A unallow', 'My name is Randall A. Pruitt and I oppose it.', false, array['Randall','Pruitt'], 'My name is [name] and I oppose it.'),
    ('mid initial A allow first surname', 'My name is Florence A. Pruitt and I oppose it.', false, array['Florence','Pruitt'], 'My name is [name] and I oppose it.'),
    ('mid initial I', 'My name is Henry I. Pruitt and I oppose it.', false, array['Henry','Pruitt'], 'My name is [name] and I oppose it.'),
    ('mid initial B', 'My name is Henry B. Lee and I oppose it.', false, array['Henry','Lee'], 'My name is [name] and I oppose it.'),
    ('margaret town', 'My name is Margaret A. Allen and I oppose it.', false, array['Margaret','Allen'], 'My name is [name] and I oppose it.'),
    ('apostrophe oneal', 'My name is Shaquille O''Neal and I oppose it.', false, array['Shaquille','Neal'], 'My name is [name] and I oppose it.'),
    ('apostrophe curly', 'My name is Henry O’Neal and I oppose it.', false, array['Henry','Neal'], 'My name is [name] and I oppose it.'),
    ('oneal alone', 'O''Neal said it best.', false, array[]::text[], 'O''Neal said it best.'),
    ('hyphen surname', 'My name is Mary Smith-Jones and I oppose it.', false, array['Mary','Smith','Jones'], 'My name is [name] and I oppose it.'),
    ('hyphen county surname', 'My name is Henry Russell-Walker and I oppose it.', false, array['Henry','Russell','Walker'], 'My name is [name] and I oppose it.'),
    ('hyphen county pair spaced', 'I talked to Henry - Walker today.', false, array['Henry','Walker'], 'I talked to [name] today.'),
    ('title pastor', 'Pastor Henry Lee asked me to speak.', false, array['Henry','Lee'], '[name] asked me to speak.'),
    ('title county', 'Commissioner Henry Lee asked me to speak.', false, array['Henry','Lee'], 'Commissioner [name] asked me to speak.'),
    ('henry county commission', 'Henry County Commission should wait.', false, array[]::text[], '[name] County Commission should wait.'),
    ('lee county henry', 'Lee County resident Henry Walker here.', false, array['Henry','Walker'], 'Lee County resident [name] here.'),
    ('phil campbell', 'Phil Campbell asked me to speak.', false, array['Phil','Campbell'], '[name] asked me to speak.'),
    ('nickname quotes', 'Henry "Lee" Walker asked me to speak.', false, array['Henry','Lee','Walker'], '[name] asked me to speak.'),
    ('lower particle', 'Maria de Leon asked me to speak.', false, array['Maria','Leon'], '[name] de [name] asked me to speak.'),
    ('lower particle mid', 'I talked to Maria de Jackson about it.', false, array['Maria','Jackson'], 'I talked to [name] de [name] about it.'),
    ('civic only run', 'I talked to Parish Mayor about it.', false, array[]::text[], 'I talked to Parish Mayor about it.'),
    ('civic only run 2', 'I talked to Apple Power about it.', false, array['Apple','Power'], 'I talked to [name] about it.'),
    ('lowercase name', 'my name is margaret allen and i oppose it', false, array['margaret','allen'], null),
    ('allcaps', 'MY NAME IS MARGARET ALLEN', false, array['MARGARET','ALLEN'], null),
    ('first only sentence', 'Thank you. Henry. Walker is my last name.', false, array['Henry','Walker'], 'Thank you. [name] is my last name.'),
    ('jr', 'Henry Walker Jr. here.', false, array['Henry','Walker'], '[name]. here.'),
    ('dr surname', 'Dr. Walker told me so.', false, array[]::text[], 'Dr. Walker told me so.'),
    ('accent', 'Me llamo José García y me opongo.', false, array['José','García'], 'Me llamo [name] y me opongo.'),
    ('newline', E'My name is Henry\nWalker and I oppose it.', false, array['Henry','Walker'], 'My name is [name] and I oppose it.'),
    ('tab', E'My name is Henry\tWalker and I oppose it.', false, array['Henry','Walker'], 'My name is [name] and I oppose it.'),
    ('nbsp', 'My name is Henry' || chr(160) || 'Walker and I oppose it.', false, array['Henry','Walker'], 'My name is [name] and I oppose it.'),
    ('zero width', 'My name is Henry' || chr(8203) || ' Walker and I oppose it.', false, array['Henry','Walker'], 'My name is [name] and I oppose it.'),
    ('ellipsis', 'My name is Henry… Walker and I oppose it.', false, array['Henry','Walker'], 'My name is [name] and I oppose it.'),
    ('St', 'My name is Henry St. Walker and I oppose it.', false, array['Henry','Walker'], 'My name is [name] and I oppose it.'),
    ('official roster combo', 'Thank you, Sam Doe, for coming.', true, array['Doe'], 'Thank you, [name], for coming.'),
    ('official unheard', 'Thank you, Florence Madison, for coming.', true, array['Florence','Madison'], 'Thank you, [name], for coming.'),
    ('official mid init', 'Thank you Florence A. Madison for coming.', true, array['Florence','Madison'], 'Thank you [name] for coming.'),
    ('official single letters', 'Thank you Sam S for coming.', true, array[]::text[], 'Thank you Sam S for coming.'),
    ('plain civic', 'The Tuscaloosa County Commission should wait.', false, array[]::text[], 'The Tuscaloosa County Commission should wait.'),
    -- redaction cases (#3191): only the name words go, the rest of the sentence stays
    ('redact intro', 'My name is Randall Pruitt and I live near the data center.', false, array['Randall','Pruitt'], 'My name is [name] and I live near the data center.'),
    ('redact title surname', 'Thank you, Mr. Pruitt.', false, array['Pruitt'], 'Thank you, Mr. [name].'),
    ('redact two names', 'I talked to Mary Church and Bob Jones about it.', false, array['Mary','Church','Bob','Jones'], 'I talked to [name] and [name] about it.'),
    ('redact every spelling', 'Randall Pruitt spoke. Pruitt said no.', false, array['Pruitt','Randall'], '[name] spoke. [name] said no.'),
    ('redact possessive', 'I live next to Randall Pruitt''s house.', false, array['Randall','Pruitt'], 'I live next to [name] house.'),
    ('redact article kept', 'A lot of people asked Randall B. Pruitt.', false, array['Randall','Pruitt'], 'A lot of people asked [name].'),
    ('redact official resident', 'Thank you, Randall Pruitt, for coming tonight.', true, array['Randall','Pruitt'], 'Thank you, [name], for coming tonight.'),
    ('redact official roster kept', 'Councilman Sam Smith and Randall Pruitt spoke.', true, array['Randall','Pruitt'], 'Councilman Sam Smith and [name] spoke.'),
    ('redact chain reversed', 'Walker, Henry. I live on the county road.', false, array['Walker','Henry'], '[name], [name]. I live on the county road.'),
    -- a list of places looks like a reversed name ("Lee, Henry"): masked on purpose, privacy over completeness (#3191)
    ('place list masked', 'We met in Northport, Tuscaloosa and Cottondale.', false, array[]::text[], 'We met in [name], [name] and [name].'),
    ('civic greeting kept', 'Good Evening Mayor and Council, I oppose it.', false, array[]::text[], 'Good Evening Mayor and Council, I oppose it.'),
    ('lone opener kept', 'Pruitt told me it was fine.', false, array[]::text[], 'Pruitt told me it was fine.'),
    -- the adversarial review of #3191: every shape that got a full name through the first draft
    ('adv I no dot', 'Thank you, Henry I Walker for coming.', false, array['Henry','Walker'], 'Thank you, [name] I [name] for coming.'),
    ('adv I commas', 'Thank you, Henry, I, Walker for coming.', false, array['Henry','Walker'], 'Thank you, [name], I, [name] for coming.'),
    ('adv particle do', 'Henry do Walker spoke.', false, array['Henry','Walker'], '[name] do [name] spoke.'),
    ('adv hyphen pair', 'Henry-Walker spoke.', false, array['Henry','Walker'], '[name] spoke.'),
    ('adv hyphen caps', 'HENRY-WALKER spoke.', false, array['HENRY','WALKER'], '[name] spoke.'),
    ('adv title then town', 'County Commissioner Phil Campbell said no.', false, array['Phil','Campbell'], 'County Commissioner [name] said no.'),
    ('adv title then city', 'Board Member Susan Moore spoke.', false, array['Susan','Moore'], 'Board Member [name] spoke.'),
    ('adv parish surname', 'I met Marion Parish today.', false, array['Marion','Parish'], 'I met [name] today.'),
    ('adv village surname', 'I met Clay Village today.', false, array['Clay','Village'], 'I met [name] today.'),
    ('adv civic names', 'Thank you, Mayor Don Street.', false, array['Don','Street'], 'Thank you, Mayor [name].'),
    ('adv civic names 2', 'I met Meta Good today.', false, array['Meta','Good'], 'I met [name] today.'),
    ('adv official roster chain', 'Thank you, Henry, Smith.', true, array['Henry','Smith'], 'Thank you, [name], [name].'),
    ('adv small caps', 'ʜᴇɴʀʏ ᴡᴀʟᴋᴇʀ spoke', false, array[]::text[], null),
    ('adv cue colon', 'My name is: randall pruitt, and I oppose.', false, array['randall','pruitt'], null),
    ('adv cue capital first', 'My name is Henry walker and I oppose.', false, array['Henry','walker'], null),
    ('adv cue title', 'My name is Mr. randall pruitt, and I oppose.', false, array['randall','pruitt'], null),
    ('cue control kept', 'The street name is going to change.', false, array[]::text[], 'The street name is going to change.'),
    ('cue control first name', 'My name is Henry and I live here.', false, array[]::text[], 'My name is Henry and I live here.'),
    -- held back whole: the filter can't tell which words are the name
    ('hold all caps', 'THANK YOU, RANDALL PRUITT.', false, array['RANDALL','PRUITT'], null),
    ('hold lower i', 'yes i talked to randall pruitt', false, array['randall','pruitt'], null),
    ('hold name cue', 'My name is randall pruitt and I oppose it.', false, array['randall','pruitt'], null),
    -- a text with no capital at all is not held (turns and quotes often start mid-sentence): a lower-case name with no
    -- cue and no lower-case "i" is the known gap (#3116)
    ('no capitals served', 'in the city.', false, array[]::text[], 'in the city.'),
    ('cue your name kept', 'Just tell me what your name is so I can call you.', false, array[]::text[], 'Just tell me what your name is so I can call you.'),
    ('stutter i kept', 'Okay, i- i- if you could work on that, great.', false, array[]::text[], 'Okay, i- i- if you could work on that, great.'),
    ('cue bare name', 'Name is randall pruitt.', false, array['randall','pruitt'], null)
),

probe_run as (
    select
        p.*,
        a.words || case when p.is_official then array['sam','smith','jane','a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z']::text[] else array[]::text[] end as words,
        a.words as base_words,
        a.names
    from probe as p cross join al as a
),

probe_judged as (
    select
        r.*,
        {{ mr_unsafe_capitals('r.quote', 'r.words', 'r.names', "'Tuscaloosa City Council'", "case when r.is_official then array['sam','smith','jane','a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z']::text[] end") }} as unsafe,
        {{ mr_turn_text_redact('r.quote', 'r.is_official', 'r.base_words', "array['sam','smith','jane','a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z']::text[]", 'r.names', "'Tuscaloosa City Council'") }} as redacted
    from probe_run as r
)

select case_name, cut_text, unsafe
from judged
where (not unsafe and cut_text ilike '%' || must_not_contain || '%' and must_not_contain <> 'zzz')
   or (unsafe and must_be_served)
   or (not unsafe and not must_be_served)
   -- the transcript redaction (#3191): no name in the served turn, and a quote served whole stays whole
   or (redacted is not null and must_not_contain <> 'zzz' and redacted ilike '%' || must_not_contain || '%')
   or (must_be_served and redacted is distinct from cut_text)

union all

select 'probe: ' || case_name, coalesce(redacted, '<held back>'), unsafe
from probe_judged as j
where j.redacted is distinct from j.want
   or exists (
        select 1 from unnest(j.must_not) as _m(nm)
        where (not j.unsafe and j.quote ~ ('\m' || _m.nm || '\M'))
           or coalesce(j.redacted, '') ~ ('\m' || _m.nm || '\M')
   )
   -- a quote served whole is the text itself; one with a name word in it must be held back
   or (not j.unsafe and cardinality(j.must_not) > 0)

union all

-- the official heard-name cut: a resident the chair called by name is cut, the official's own words stay
select 'official heard-name cut' as case_name, c.cut_text, false as unsafe
from (
    select {{ mr_cut_heard_names("'Next up, Jane Doe. Thank you for coming.'", "'Jane\\s+Doe'", "'Doe'") }} as cut_text
) as c
where c.cut_text not like '%Jane D.%' or c.cut_text like '%Doe%'
