{#-
    The rules a topic clip of Reels has to pass (#5698), in one place, so the models and their tests can't drift apart.

    reel_topic_min_mentions: how often the topic's own phrases must be said in the clip's minute. Two blind judges read
    73 clips with 4 or more and 40 with 3: 81% and 62% were about their topic. With 4 and the first topics below held
    back, 105 of 120 clips from meetings nobody had looked at were (87.5%).

    reel_held_topic_ids: topics whose phrases often mean something else, so none of their clips are made. Animal shelters
    (100017) catches loose-dog calls, Entertainment (100146) sports fields, Gas stations (100107) places used as
    landmarks; Parks funding (100016) and Swimming pools (100131) both catch any splash pad. Children, youth and childcare
    (100143) is held back for minors' privacy as well. Viral (100902) isn't a topic of public business.

    The third round, of the clips as built (30 December 2026): 110 and 108 of 120 (91.7% and 90.0%).

    reel_home_words_pattern: a speaker giving a home address or saying where they live. The recording can't be redacted,
    so the clip is left out. reel_name_and_address_pattern is the way it is said at a New England town meeting, a name and
    a street number ("Pat Doe, 45 Oak Circle"). It needs the capitals, so use it with !~ and not !~*.

    reel_unsafe_speech_pattern: the words api/content_safety.py keeps out of speakers' own words (UNSAFE_SPEECH_PG_PATTERN).
    tests/test_reel_topic_rules_5698.py fails when the two differ.
-#}

{% macro reel_topic_min_mentions() -%}
4
{%- endmacro %}

{% macro reel_held_topic_ids() -%}
100016, 100017, 100107, 100131, 100143, 100146, 100902
{%- endmacro %}

{% macro reel_home_words_pattern() -%}
'\m(my (home )?address|my name is .{0,60}\m(address|i live|i reside|resident (of|at))\M|i (live|reside) (at|on|off)|we (live|reside) (at|on|off)|(reside|residing|lives) at|name and address|(my|our) (own )?(house|home|street|driveway|(front |back ?)?yard))\M'
{%- endmacro %}

{% macro reel_name_and_address_pattern() -%}
'(^|[>.?!] *|\m(Uh|Um|Hi|Hello|I''m),? )([A-Z][a-z]+,? ){2,3}(from |of |at )?[0-9]{1,5} ([A-Z][A-Za-z]+ ){1,3}(Street|St|Avenue|Ave|Road|Rd|Drive|Lane|Court|Circle|Way|Boulevard|Place|Terrace)\M'
{%- endmacro %}

{% macro reel_unsafe_speech_pattern() -%}
'\y(porn\w*|xxx|nsfw|nud(e|es|ity|ist|ists)|topless|strip ?(club|clubs|tease|per|pers|show)|striptease|sex (show|party|club|work|toys?)|sexually explicit|erotic\w*|escort (service|services|agency)|adult (entertainment|film|films|video|videos|only|store)|adults[ -]only|onlyfans|fetish\w*|bdsm|gore (film|films|movie|movies|video|videos|fest)|snuff film|how to (kill|hang) yourself|pro[ -]ana|white (power|pride)|online casino|free crypto|payday loans?|f+u+c+k+\w*|motherf\w*|(bull)?shit\w*|bitch\w*|ass ?holes?|bastards?|dick(head|heads)?|pussy|cunt\w*|whores?|sluts?|(god)?damn\w*|piss(ed)? off|n[i1]gg\w*|f[a4]gg?(ot|ots)?|k[i1]kes?|sp[i1]cs?|ch[i1]nks?|wetbacks?|retard(ed|s)?|trann(y|ies)|(kill|shoot|hang|lynch|stab|beat) (him|her|them|you|those|these|all)|should be (shot|hanged|hung|killed|lynched)|go back to (your|their) (own )?country|rap(e|ed|es|ing|ist|ists)|molest\w*|pedophil\w*|suicid\w*|genocid\w*)\y'
{%- endmacro %}
