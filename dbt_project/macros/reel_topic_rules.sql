{#-
    The rules a topic clip of Reels has to pass (#5698), in one place, so the models and their tests can't drift apart.

    reel_topic_min_mentions: how often the topic's own phrases must be said in the clip's minute. Two blind judges read
    73 clips with 4 or more and 40 with 3: 81% and 62% were about their topic. With 4 and the first topics below held
    back, 105 of 120 clips from meetings nobody had looked at were (87.5%).

    reel_held_topic_ids: topics whose phrases often mean something else, so none of their clips are made. Animal shelters
    (100017) catches loose-dog calls, Entertainment (100146) sports fields, Gas stations (100107) places used as
    landmarks; Parks funding (100016) and Swimming pools (100131) both catch any splash pad. Children, youth and childcare
    (100143) is held back for minors' privacy as well. Viral (100902) isn't a topic of public business.

    The third round, of the clips as built (30 December 2026): 110 and 108 of 120 (91.7% and 90.0%). The fourth, of the
    clips after the safety rules: 108 and 103 of 120 (90.0% and 85.8%), under the mark of 9 in 10 from both.

    reel_topic_said_enough: so 4 mentions are enough only when they are at least 3 different phrases, and 5 always are. In
    the third and fourth rounds, clips with 4 mentions in fewer phrases were about their topic 8 times in 10: the phrase was
    often a name (a solid waste coalition paying a fee) or a list being read. The rest were 96.6% and 95.2%. Checked on 160
    clips from meetings nobody had looked at: 158 and 154 were about their topic (98.8% and 96.2%).

    reel_young_age_pattern: an age under 18 ("a 15-year-old"), which decision_clip_youth_pattern has no word for.

    reel_home_words_pattern: a speaker giving a home address or saying where they live. The recording can't be redacted,
    so the clip is left out. reel_name_and_address_pattern is the way it is said at a New England town meeting, a name and
    a street number ("Pat Doe, 45 Oak Circle"). It needs the capitals, so use it with !~ and not !~*.

    reel_spoken_address_pattern: a street number and street said by someone introducing themselves: soon after a greeting,
    a name or the word address, or just before they start with "I". A street in the staff's own words ("the rezoning at 100
    Example Road") is the business of the meeting and stays.

    reel_own_story_pattern: a speaker on their own, or a relative's, illness, addiction, disability, arrest, eviction or death.
    first_person_status_regex was written for one-line quotes and misses most ways to say it in a whole minute.

    reel_unsafe_speech_pattern: the words api/content_safety.py keeps out of speakers' own words (UNSAFE_SPEECH_PG_PATTERN).
    tests/test_reel_topic_rules_5698.py fails when the two differ.
-#}

{% macro reel_topic_min_mentions() -%}
4
{%- endmacro %}

{% macro reel_topic_screen_min_mentions() -%}
2
{%- endmacro %}

{% macro reel_minute_jev_cutoff() -%}
{{ var('reel_minute_jev_cutoff', 1.01) }}
{%- endmacro %}

{% macro reel_topic_said_enough(mentions, phrases) -%}
({{ mentions }} >= 5 or ({{ mentions }} >= {{ reel_topic_min_mentions() }} and cardinality({{ phrases }}) >= 3))
{%- endmacro %}

{% macro reel_held_topic_ids() -%}
100016, 100017, 100107, 100131, 100143, 100146, 100902
{%- endmacro %}

{% macro reel_young_age_pattern() -%}
'\m([1-9]|1[0-7]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen)[- ]?years?[- ]olds?\M'
{%- endmacro %}

{% macro reel_home_words_pattern() -%}
'\m(my (home )?address|my name is .{0,60}\m(address|i live|i reside|resident (of|at))\M|i (live|reside) (at|on|off)|we (live|reside) (at|on|off)|(reside|residing|lives) at|name and address|(my|our) (own )?(house|home|street|driveway|(front |back ?)?yard))\M'
{%- endmacro %}

{% macro reel_name_and_address_pattern() -%}
'(^|[>.?!] *|\m(Uh|Um|Hi|Hello|I''m),? )([A-Z][a-z]+,? ){2,3}(from |of |at )?[0-9]{1,5} ([A-Z][A-Za-z]+ ){1,3}(Street|St|Avenue|Ave|Road|Rd|Drive|Lane|Court|Circle|Way|Boulevard|Place|Terrace)\M'
{%- endmacro %}

{% macro reel_spoken_address_pattern() -%}
'(\maddress\M.{0,80}|\m(name is|name''s|name and|for the record|your name|good (morning|evening|afternoon)|hello|hi|i''m|i am|thank you|resident|go ahead|come (on )?(up|forward)|welcome)\M[^?!]{0,80})\m[0-9]{1,5},? ((uh|um),? )?(([nsew]|north|south|east|west)\.? )?([a-z0-9''.-]+ ){1,3}(street|st|avenue|ave|road|rd|drive|dr|lane|ln|court|ct|circle|cir|way|boulevard|blvd|place|pl|terrace|highway|hwy|parkway|trail|loop|pike|run|ridge)\M|\m[0-9]{1,5},? ((uh|um),? )?(([nsew]|north|south|east|west)\.? )?([a-z0-9''.-]+ ){1,3}(street|st|avenue|ave|road|rd|drive|dr|lane|ln|court|ct|circle|cir|way|boulevard|blvd|place|pl|terrace|highway|hwy|parkway|trail|loop|pike|run|ridge)\M.{0,40}\m(i|i''m|i''ve|my)\M'
{%- endmacro %}

{% macro reel_own_story_pattern() -%}
'\m(i|i''m|i''ve|i''d|me|myself|my|our)\M[^.?!]{0,50}\m(an? (recovering )?(addict|alcoholic|felon)|addicted|in rehab|to rehab|sober|in recovery|disabled|a disability|my disability|diagnosed|have cancer|had cancer|bipolar|ptsd|hiv|dialysis|(to|in|from|of|out of) (prison|jail)|incarcerated|(got|was|been|were|get) (arrested|evicted|homeless|abused|convicted)|bankrupt|bankruptcy|food stamps|a fixed income|undocumented)\M|\m(i am|i''m|i was|i became|i have been|i''ve been|we were) (also |once |actually )?homeless\M|\m(my|our) (son|daughter|brother|sister|husband|wife|mother|mom|father|dad|child|kid|grandson|granddaughter|nephew|niece|cousin|friend|fianc\w*|partner)\M[^.?!]{0,50}\m(overdos\w*|addict\w*|rehab|passed away|died|killed|disabled|disability|cancer|diagnos\w*|wheelchair|prison|jail|arrested|homeless|dementia|alzheimer\w*)\M'
{%- endmacro %}

{% macro reel_unsafe_listing_pattern() -%}
'\y(porn\w*|xxx|nsfw|nud(e|es|ity|ist|ists)|topless|strip ?(club|clubs|tease|per|pers|show)|striptease|sex (show|party|club|work|toys?)|sexually explicit|erotic\w*|escort (service|services|agency)|adult (entertainment|film|films|video|videos|only|store)|adults[ -]only|onlyfans|fetish\w*|bdsm|gore (film|films|movie|movies|video|videos|fest)|snuff film|how to (kill|hang) yourself|pro[ -]ana|white (power|pride)|online casino|free crypto|payday loans?)\y'
{%- endmacro %}

{% macro reel_unsafe_speech_pattern() -%}
'\y(porn\w*|xxx|nsfw|nud(e|es|ity|ist|ists)|topless|strip ?(club|clubs|tease|per|pers|show)|striptease|sex (show|party|club|work|toys?)|sexually explicit|erotic\w*|escort (service|services|agency)|adult (entertainment|film|films|video|videos|only|store)|adults[ -]only|onlyfans|fetish\w*|bdsm|gore (film|films|movie|movies|video|videos|fest)|snuff film|how to (kill|hang) yourself|pro[ -]ana|white (power|pride)|online casino|free crypto|payday loans?|f+u+c+k+\w*|motherf\w*|(bull)?shit\w*|bitch\w*|ass ?holes?|bastards?|dick(head|heads)?|pussy|cunt\w*|whores?|sluts?|(god)?damn\w*|piss(ed)? off|n[i1]gg\w*|f[a4]gg?(ot|ots)?|k[i1]kes?|sp[i1]cs?|ch[i1]nks?|wetbacks?|retard(ed|s)?|trann(y|ies)|(kill|shoot|hang|lynch|stab|beat) (him|her|them|you|those|these|all)|should be (shot|hanged|hung|killed|lynched)|go back to (your|their) (own )?country|rap(e|ed|es|ing|ist|ists)|molest\w*|pedophil\w*|suicid\w*|genocid\w*)\y'
{%- endmacro %}

{# A recording the page can play from the source itself: a direct http(s) link to a video file (#5988). #}
{% macro is_direct_video_file(url) -%}
coalesce({{ url }} ~* '^https?://[^[:space:]]+\.(mp4|m4v|webm|mov)(\?|$)', false)
{%- endmacro %}
