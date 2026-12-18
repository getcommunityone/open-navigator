{#-
    Name filter for served Pass 2 quotes (#3085, parent #3076). ALLOWLIST rule: privacy wins over completeness.
    A non-official quote is served only when every capitalised word in it is provably safe (mr_unsafe_capitals below).
    Nothing tries to recognise a name any more, so a name the patterns never imagined cannot slip through: a capitalised
    word we cannot prove is held back, and the whole quote with it.
    Regexes are Postgres ARE. Pattern text sits in set-blocks so Jinja does not read backslashes.
-#}

{#- Civic and topic words, lower case. One list, edit here. A word on it is safe on its own and, joined with the
    meeting's own place and body words, lets a capitalised run through. It must never hold a given name or a surname
    (no months like April or May, no Will, no Strong): the run rule below is the only thing that clears a run.
    The last line holds spoken replies and floor words (#3090): the speaker-turn transcript is full of "Yeah," "Second."
    and "Aye.", which are no one's name. The opening words of a meeting follow (#3191): "Pledge of Allegiance", "the
    invocation", "loving God", "Amen". The last three lines (#3116) are what held real quotes back most on 1,321 sides
    (2026-12-18): topic acronyms (STR short-term rentals, ALPR and LPR plate readers, LNG, TIF, DOJ, ALDOT, AWS, QTS, SSP
    syringe services), a few civic nouns, and openers said before a comma ("Respectfully, ..."). -#}
{% macro mr_civic_words() -%}
{{ return([
  'city','county','council','commission','commissioner','commissioners','board','planning','zoning','mayor',
  'chairman','chairwoman','chair','chairperson','councilman','councilwoman','councilmember','councilmembers',
  'member','members','department','police','fire','school','schools','highway','road','street','avenue','drive',
  'boulevard','district','committee','authority','agency','office','library','hospital','university','college',
  'public','works','safety','health','water','utilities','utility','data','center','centers','amazon','google',
  'ai','meta','microsoft','alabama','power','flock','airbnb','openai','nvidia','apple','tesla','oracle','facebook',
  'agenda','ordinance','resolution','meeting','session','hearing','comment','comments','item','state','states',
  'united','america','american','sheriff','township','village','town','borough','parish',
  'yes','no','okay','ok','well','so','and','but','or','because','however','also','now','today','tonight','thank',
  'thanks','you','we','they','he','she','it','this','that','these','those','there','here','what','when','where',
  'why','how','who','if','as','the','a','an','of','in','on','at','to','for','from','with','by','not','please',
  'good','evening','morning','afternoon','hello','hi','again','still','only','one','two','three','first','all',
  'my','our','your','their','his','her','its','is','are','was','were','be','do','don','can','would','should',
  'could','let','um','uh','sir','madam','ladies','gentlemen','folks','everyone','everybody','monday','tuesday',
  'wednesday','thursday','friday','saturday','sunday','mr','mrs','ms','dr',
  'yeah','yep','nope','aye','nay','sure','second','seconded','motion','correct','sorry','oh','alright','absolutely',
  'exactly','perfect','president','councilor','councilors',
  'pledge','allegiance','invocation','god','amen',
  'str','strs','alpr','alprs','lpr','lprs','lng','tif','doj','aldot','aws','qts','ssp','ssps',
  'moratorium','hospitality','transportation','property','community',
  'respectfully','obviously','basically','surely','otherwise','yet','listen'
]) }}
{%- endmacro %}

{#- Whole phrases (lower case) safe as a run although no single word proves them. Words must also be in the lists. -#}
{% macro mr_civic_phrases() -%}
{{ return(['alabama power','georgia power','data center','data centers','united states','thank you','good evening','good morning','good afternoon','mr chair','madam chair','ladies and gentlemen']) }}
{%- endmacro %}

{#- Words that prove a run of two or more capitalised words is a place, body or thing, not a person ("Washington
    County", "Planning Commission"). Titles (Mayor, Chairman) are NOT here: a title in front of a surname proves nothing. -#}
{% macro mr_run_proof_words() -%}
{{ return(['city','county','council','commission','board','department','school','schools','highway','road','street',
  'avenue','drive','boulevard','district','committee','authority','agency','office','library','hospital',
  'university','college','center','centers','data','police','fire','township','village','parish','borough']) }}
{%- endmacro %}

{#- The proof words that are also what a surname or a street is called. A run proven only by these ("Margaret Street") does not
    clear the words beside them unless it is whole in names or place_text. -#}
{% macro mr_street_proof_words() -%}
{{ return(['street','road','avenue','drive','boulevard','highway','center','centers']) }}
{%- endmacro %}

{#- Last words that make a capitalised run a place, body or company, not a person. Lower case. -#}
{% macro mr_place_suffix_words() -%}
{{ return([
  'county','city','town','council','commission','board','department','street','road','avenue','drive','boulevard',
  'school','schools','district','committee','center','centre','river','creek','company',
  'authority','association','water','electric','utilities','university','college','hospital','patrol','police',
  'sheriff','fire','corporation','inc','llc','state','states','america','highway','parkway','baptist','methodist',
  'club','foundation','coalition','project','charities','comment','comments','life','lives','matter','matters',
  'eve','bible','ministries','ministry','cathedral','hearing','meeting','night','centers','services','works',
  'agency','office','chamber','planning','zoning','housing','safety','security','government','administration',
  'members','member','commissioners','chair','chairman','attorney'
]) }}
{%- endmacro %}


{#- Calendar and caption words (#3187). These are never on the allowlist: April, May and June are given names. They are
    safe only inside a date or time, decided per token in mr_unsafe_capitals, and a safe one is taken out of the check
    (it ends a run like a comma). -#}
{% macro mr_month_words() -%}
{{ return(['january','february','march','april','may','june','july','august','september','october','november','december']) }}
{%- endmacro %}

{% macro mr_weekday_words() -%}
{{ return(['monday','tuesday','wednesday','thursday','friday','saturday','sunday']) }}
{%- endmacro %}

{#- Words that may stand capitalised right before a date month ("Since May 5th", "On April 28th"). None is a name; each is
    safe only in that place. -#}
{% macro mr_date_lead_words() -%}
{{ return(['on','in','of','by','from','to','at','as','for','this','today','tonight','now','since','until','till',
  'through','before','after','last','next','every','each','during','starting','beginning','ending','effective']) }}
{%- endmacro %}

{#- Abbreviated titles: a month after "Mrs." is a surname ("Mrs. May 5 times"), not a date. -#}
{% macro mr_title_abbrev_words() -%}
{{ return(['mr','mrs','ms','miss','mx','dr','rev','fr','st','hon','prof','sen','rep','gov','lt','sgt','capt','col','gen','jr','sr']) }}
{%- endmacro %}

{#- Spelled day ordinals, lower case, that may follow a month ("May first"). -#}
{% macro mr_ordinal_words() -%}
{%- set units = ['first','second','third','fourth','fifth','sixth','seventh','eighth','ninth'] -%}
{%- set out = units + ['tenth','eleventh','twelfth','thirteenth','fourteenth','fifteenth','sixteenth','seventeenth',
  'eighteenth','nineteenth','twentieth','thirtieth','thirty-first'] -%}
{%- for u in units -%}{%- do out.append('twenty-' ~ u) -%}{%- endfor -%}
{{ return(out) }}
{%- endmacro %}

{#- The only words a bracketed or parenthesised caption tag may hold ("[Music]", "(Applause)", "[Speaking Spanish]").
    A bracket with any other word in it ("[Jane Doe]") is not a tag and is checked like the rest of the quote. Words that
    are also surnames (Cross, Talk, End, Sound, Static, Gavel ...) are left out on purpose. A few left in (Music,
    Silence, Cheers) are rare surnames: they stay safe only because a tag inside a quote becomes mr_tag_mark(), which
    never makes the word before it a sentence opener. Keep that guard if this changes. -#}
{% macro mr_caption_tag_words() -%}
{{ return(['music','musical','playing','plays','applause','applauding','clapping','laughter','laughing','laughs',
  'cheering','cheers','inaudible','unintelligible','indistinct','crosstalk','chatter','silence','foreign','speaking',
  'spanish','language','coughing','coughs','beeping','upbeat','instrumental','singing','no','audio','and']) }}
{%- endmacro %}

{#- The mark a caption tag inside a quote becomes in the check text (a private-use character, never served). -#}
{% macro mr_tag_mark() -%}chr(57352){%- endmacro %}

{#- The text the capitals check reads (never served): caption tags taken out, and "9:41 A.M." written "9:41 AM".
    A tag that opens the quote is dropped, so the words after it are read as the quote's start ("[Music] Welcome
    everyone."). Any other tag becomes mr_tag_mark(), which the check skips when it groups runs, so the words on both
    sides still join into one run ("Jane [Applause] Doe" is held back), and which is not a lower-case word, so the word
    before it never becomes a safe sentence opener ("Jane (Inaudible) said" stays held back, review of #3187).
    Dropping the dots of A.M. can only make a following word fail its sentence-opener test, never pass it. -#}
{% macro mr_check_text(expr) -%}
{#- "[name]", the mask a redacted word becomes (#3191), is read like a caption tag, so a re-check of redacted text
    never treats it as a lower-case word or a run end. -#}
{%- set tagw = (mr_caption_tag_words() + ['name']) | join('|') -%}
{%- set p_tag -%}(?:\[|\()\s*(?:{{ tagw }})(?:[\s,&/-]+(?:{{ tagw }}))*\s*(?:\]|\)){%- endset -%}
{%- set p_lead_tag -%}^\s*(?:{{ p_tag }}\s*)+{%- endset -%}
{%- set p_ampm -%}([0-9]\s*[AaPp])\.\s?([Mm])\.?{%- endset -%}
regexp_replace(regexp_replace(regexp_replace({{ expr }},
  '{{ p_lead_tag }}', '', 'i'),
  '{{ p_tag }}', ' ' || {{ mr_tag_mark() }} || ' ', 'gi'),
  '{{ p_ampm }}', '\1\2', 'g')
{%- endmacro %}


{#- Contact details out of a quote: email, phone, street address. -#}
{% macro mr_scrub(expr) -%}
{%- set p_email -%}[[:alnum:]._%+-]+@[[:alnum:].-]+\.[[:alpha:]]{2,}{%- endset -%}
{%- set p_phone -%}\m(?:\+?1[ .-]?)?\(?[0-9]{3}\)?[ .-]?[0-9]{3}[ .-]?[0-9]{4}\M{%- endset -%}
{%- set p_addr -%}\m[0-9]{1,6}\s+(?:(?:[[:upper:]][[:alpha:]]*|[0-9]+(?:st|nd|rd|th))\s+){1,3}(?:Street|St|Road|Rd|Avenue|Ave|Drive|Dr|Lane|Ln|Boulevard|Blvd|Court|Ct|Way|Circle|Highway|Hwy|Parkway|Pkwy|Place|Pl)\M\.?{%- endset -%}
regexp_replace(regexp_replace(regexp_replace({{ expr }},
  '{{ p_email }}', '[email removed]', 'g'),
  '{{ p_phone }}', '[phone removed]', 'g'),
  '{{ p_addr }}', '[address removed]', 'g')
{%- endmacro %}


{#-
    Cut the names the transcript heard for the meeting's non-official speakers out of an OFFICIAL or staff quote (a
    resident a chair called by name): full_alt is a regex alternation of heard full names, sur_alt of heard surnames
    (either may be null). The name becomes "First L.". expr is already scrubbed. This is optional shortening for official
    quotes only; it is never the guard for a resident's quote.
-#}
{% macro mr_cut_heard_names(expr, full_alt, sur_alt) -%}
{%- set m0 = 'chr(57344)' -%}
{%- set m1 = 'chr(57345)' -%}
{%- set m2 = 'chr(57346)' -%}
{%- set m3 = 'chr(57347)' -%}
{%- set ns_words -%}{%- for w in mr_place_suffix_words() -%}[{{ w[0] | upper }}{{ w[0] }}]{{ w[1:] }}{{ '|' if not loop.last }}{%- endfor -%}{%- endset -%}
{%- set e10 -%}case when {{ full_alt }} is null then {{ expr }} else
  regexp_replace(regexp_replace({{ expr }},
    '\m(' || {{ full_alt }} || ')\M', {{ m0 }} || '\1' || {{ m1 }}, 'gi'),
    {{ m0 }} || '([^[:space:]' || {{ m1 }} || ']+)(?:\s+[^' || {{ m1 }} || ']*)?\s+([^[:space:]' || {{ m1 }} || '])[^[:space:]' || {{ m1 }} || ']*' || {{ m1 }},
    '\1 \2.', 'g') end{%- endset -%}
{%- set e11 -%}case when {{ sur_alt }} is null then {{ e10 }} else
  regexp_replace(regexp_replace({{ e10 }},
    '\m(' || {{ sur_alt }} || ')\M(?!\s+(?:{{ ns_words }})\M)', {{ m2 }} || '\1' || {{ m3 }}, 'g'),
    {{ m2 }} || '(.)[^' || {{ m3 }} || ']*' || {{ m3 }}, '\1.', 'g') end{%- endset -%}
regexp_replace({{ e11 }}, '(\s[[:upper:]]\.)\.+', '\1', 'g')
{%- endmacro %}

{#- Civic words that are also a given name or a surname (Power, Street, Parish, Good, Don ...). They stay on the civic list
    (a lone one is safe), but they count as name words: a run of civic words may hold at most one of them, a chain counts
    them, and redaction replaces them. Lower case. -#}
{% macro mr_name_like_civic_words() -%}
{{ return(['power','street','road','parish','good','apple','tesla','america','don','ai','meta','town','village','monday','friday','sunday']) }}
{%- endmacro %}

{#- Lower-case particles inside a person's name ("Maria de Leon", "Henry van Walker"): they join a name chain. -#}
{% macro mr_name_particle_words() -%}
{{ return(['de','del','della','der','den','da','das','do','dos','di','du','van','vander','vande','von','zu','la','le','st',
  'bin','bint','ibn','abu','al','el','ben','mac','mc','ap','af','te','ten','ter','op','y','e']) }}
{%- endmacro %}

{#- Words that make a government name a place, not a person's name ("Mountain Brook" is a person nowhere, "Phil Campbell"
    is a town and a person). A run proven only because it is a whole government name needs one of them (or must sit in
    the meeting's own body or place text), else it is treated as a name. Lower case. Words that are common surnames
    (Hill, Park, Grove, Wood, Field, Brook ...) are left out on purpose. -#}
{% macro mr_place_name_words() -%}
{{ return(['new','north','south','east','west','mount','mountain','lake','beach','island','isle','shores','heights',
  'springs','falls','valley','bluff','bluffs','creek','river','bay','port','harbor','point','gardens','junction',
  'crossroads','station','landing','fort','saint','san','santa','los','las','del','grand','upper','lower','little',
  'big','old','plains','prairie','canyon','rapids','vista','hills','gulf','cove','pines','oaks','meadows']) }}
{%- endmacro %}

{#- The mask a redacted name word becomes in served text (#3191). The API's own redaction uses the same text. -#}
{% macro mr_name_mask() -%}'[name]'{%- endmacro %}

{#-
    The name scan (#3085, #3162, #3187, #3191): a one-row derived table (hold boolean, stems text[]) for one text.
    stems are the capitalised words that must not be served (exact spelling, a possessive 's taken off); hold is true when
    the text must be held back whole because the filter cannot tell which words are the name.
    expr   : the contact-scrubbed text.
    words  : text[] of lower-case safe words (civic list + US state names + the meeting state's government names + the
             meeting's body and place words).
    names  : text[] of lower-case whole phrases that are a government or state name in the meeting's state.
    place_text : text the meeting named as its body and place (null ok); a run found inside it is a named body.
    name_words : optional text[] of lower-case roster and heard official names (official text only, #3162); a run made
             only of these and civic words is the official's own name and passes.

    A capitalised word is SAFE (the word "I" and its contractions are always safe) when:
      (b) it opens a sentence (or the text) and the next token is a lower-case word, and the sentence end before it is
          not the dot of a title or an initial ("Mrs. Madison said" and "Henry B. Lee" do not open a sentence, #3191);
      (c) it is on `words` (a possessive 's is ignored; each part of a hyphenated word is checked);
      (d) in a run of two or more capitalised words in a row, EVERY word must pass (c), and the run must also be proven a
          place or body, LOCALLY (#3162): the whole run is a phrase in `names` or mr_civic_phrases() or sits inside
          place_text; or it holds a proof word and the words left once the civic words are taken out are one whole
          entry in `names` or sit inside place_text; or it is made of civic words only, with a proof word or with at most
          one name-like civic word (mr_name_like_civic_words: "Good Evening Mayor" passes, "Don Street" does not). A
          street-type proof word (mr_street_proof_words) does not clear a leftover word. "Jane Montgomery" fails (Jane);
          "Virginia Washington" fails (two state names, no proof); "Margaret Allen District" fails; "Tuscaloosa City
          Council" passes (tuscaloosa is a government). A run proven only as a whole government name must also hold a
          place word (mr_place_name_words) or sit in place_text: "Phil Campbell" (an Alabama town) is a name (#3191). A
          proof word clears leftover words only when the run ends on a civic word or holds a place word ("County
          Commissioner Phil Campbell" fails), and a name-like proof word (Parish, Town, Village) clears none.
      (e) a hyphenated word with two capitalised name parts ("Henry-Walker") fails unless it is a whole government name
          or sits in place_text (#3191).
    Commas, colons, semicolons, dashes, digits, brackets, slashes, ampersands and quotes all end a run, and a word before
    one is not sentence-initial-safe ("Mary, I live ...").
    Dates, times and caption tags (#3187): the check reads mr_check_text(expr), and a month inside a date, AM/PM after a
    clock time and a capitalised ordinal suffix are out of the check (cal CTE).

    Which words are flagged (stems):
      * every word of an unsafe run, except the civic words that are never a name ("Councilman [name]", "[name] County
        Commission"); a single letter other than A is always flagged;
      * NAME CHAINS (#3191): name words that each pass alone but sit together across a mark are a name ("Lee, Henry",
        'Henry "Lee" Walker', "Henry - Walker", "Henry… Walker", "Henry I. Pruitt", "Thank you. Henry. Walker is my
        last name."). A chain links the units (a word in a one-word run or in an unsafe run) with nothing between them but
        marks (comma, quote, dash, bracket, slash, colon, ellipsis, a caption tag), a name particle (de, van ...), the
        dot of an initial or a title, the "I" of an initial ("Henry I. Pruitt", "Henry I Walker"), or a sentence end next
        to a one-word sentence. A lower-case word, a digit, a date or time, another sentence end, or a proven place run
        ends a chain. A chain with two or more name words (a capitalised word that is not a never-a-name civic word),
        at least one of them not a roster or heard official name (official text), has every name word and single letter
        flagged.
    Held back whole (hold), because the filter cannot tell which words are the name:
      * the text has no lower-case letter and some word is flagged (all caps: case says nothing);
      * the lower-case pronoun "i" appears (not a stutter "i-" or a zone "i3"): casing is not to be trusted, so a
        lower-case name would pass. A text with no capital at all is NOT held: turns and quotes often start mid-sentence
        ("in the city."), so it would cost 1,865 served turns; a lower-case name there is the known gap;
      * small-capital, modifier, circled or full-width letters appear (case can't be read);
      * "name is", "name was" or "name's" is followed, past punctuation or a title, by a lower-case word, or by a
        capitalised word and an uncommon lower-case word ("my name is margaret allen", "My name is Henry walker").
-#}
{% macro mr_name_scan(expr, words, names, place_text, name_words=none) -%}
{%- set nw = name_words if name_words else 'array[]::text[]' -%}
{#- Tokens: a word (a hyphen or apostrophe inside it stays in it), the sentence punctuation, and ANY other single mark
    (dash, en/em dash, digit, bracket, slash, ampersand, quote). Every one of them ends a run (#3162). -#}
{#- A no-break, thin or zero-width space is a space, not a mark: as a mark it would split "Henry Walker" into two lone,
    allowlisted words (review of #3164). -#}
{%- set tokpat -%}[[:alpha:]](?:[[:alpha:]''’-]*[[:alpha:]''’])?|[.!?,;:]|[^[:alpha:][:space:].!?,;:   -‍    ⁠　﻿]{%- endset -%}
{%- set strip -%}(?:''|’)s?${%- endset -%}
{%- set cue -%}(?:\m(?:[Mm]y|[Hh]is|[Hh]er|[Yy]our|[Ff]irst|[Ll]ast|[Ff]ull)[[:space:]\u00a0\u200b-\u200d\u2060\ufeff]+|^(?:[[:space:]\u00a0\u200b-\u200d\u2060\ufeff]|[[:punct:]])*)[Nn]ame(?:[[:space:]\u00a0\u200b-\u200d\u2060\ufeff]+(?:is|was)|(?:''|’)s)(?:[[:space:]\u00a0\u200b-\u200d\u2060\ufeff]|[[:punct:]])*(?:(?:[Mm]r|[Mm]rs|[Mm]s|[Dd]r)\.?[[:space:]\u00a0\u200b-\u200d\u2060\ufeff]+)?(?:(?!(?:not|a|an|the|on|in|so|and|for|please|again|good|um|uh|hi|hello|if|because|is|was|also|actually|just|still|really|very|spelled|listed|going|gonna|being|now|changed|changing|required|important|correct|right|wrong|misspelled|different|same|already|there|here|known|located|printed|written|called|pronounced|up|out)\M)[[:lower:]]|[[:upper:]][[:alpha:]''’-]*[[:space:]\u00a0\u200b-\u200d\u2060\ufeff]+(?!(?:and|from|with|here|speaking|of|the|i|im|a|at|on|in|to|for|but|so|my|we|it|that|who|resident|residing|representing|live|lives|am|is|was|again|tonight|today|sir|thank|thanks|please|okay|ok|and)\M)[[:lower:]]){%- endset -%}
{%- set civic_all = mr_civic_words() + mr_run_proof_words() -%}
{%- set proof = mr_run_proof_words() | map('tojson') | join(',') | replace('"', "'") -%}
{#- a name-like proof word (Parish, Town) proves no leftover word: "Marion Parish" is a person too (#3191) -#}
{%- set strongproof = mr_run_proof_words() | reject('in', mr_street_proof_words()) | reject('in', mr_name_like_civic_words()) | map('tojson') | join(',') | replace('"', "'") -%}
{%- set civic = civic_all | map('tojson') | join(',') | replace('"', "'") -%}
{%- set never = civic_all | reject('in', mr_name_like_civic_words()) | map('tojson') | join(',') | replace('"', "'") -%}
{%- set namelike = mr_name_like_civic_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set particles = mr_name_particle_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set placew = mr_place_name_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set phrases = mr_civic_phrases() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set month_list = mr_month_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set weekday_list = mr_weekday_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set lead_list = mr_date_lead_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set title_list = mr_title_abbrev_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set ordinal_list = mr_ordinal_words() | map('tojson') | join(',') | replace('"', "'") -%}
(
    with tok as (
        select _m.t[1] as w, _m.i
        from regexp_matches({{ mr_check_text(expr) }}, '{{ tokpat }}', 'g') with ordinality as _m(t, i)
    ),
    nb as (
        select _t.i, _t.w,
               lag(_t.w) over (order by _t.i)     as prev_w,
               lag(_t.w, 2) over (order by _t.i)  as prev2_w,
               lead(_t.w) over (order by _t.i)    as next_w,
               lead(_t.w, 2) over (order by _t.i) as next2_w,
               -- position counting no caption-tag mark, so a tag never splits a run
               count(*) filter (where _t.w <> {{ mr_tag_mark() }}) over (order by _t.i) as j
        from tok as _t
    ),
    -- dates and times (#3187). A month is a date only when (1) a day number, ordinal or year follows it ("April 28th",
    -- "May 5", "April 2026", "May first"), or a weekday stands right before it and only punctuation or the end follows
    -- ("Tuesday, April."); and (2) nothing before it can be a first name it completes: the quote opens with it, or the
    -- token before is a lower-case word, a mark other than . ! ?, a sentence end not after a title ("Mrs. May 5" fails),
    -- a weekday or a date lead word ("Since May 5th"). "April Jones said", "Thank you, May Smith", "Florence May 5"
    -- and "On Friday May Washington" stay held back. AM or PM is a time only right after a digit and before no capital
    -- but a weekday. An ordinal suffix written in capitals ("28TH") after a digit is part of the number.
    cal as (
        select
            _n.*,
            (
                _n.w ~ '^[[:upper:]]'
                and lower(_n.w) = any(array[{{ month_list }}])
                and (
                    _n.next_w ~ '^[0-9]$'
                    or _n.next_w = any(array[{{ ordinal_list }}])
                    or (
                        (lower(_n.prev_w) = any(array[{{ weekday_list }}])
                         or (_n.prev_w = ',' and lower(_n.prev2_w) = any(array[{{ weekday_list }}])))
                        and (_n.next_w is null or _n.next_w ~ '^[.!?,;:]$')
                    )
                )
                and (
                    _n.prev_w is null
                    or _n.prev_w ~ '^[[:lower:]]'
                    or (_n.prev_w !~ '^[[:alpha:]]' and _n.prev_w !~ '^[.!?]$' and _n.prev_w <> {{ mr_tag_mark() }})
                    or (_n.prev_w ~ '^[.!?]$' and coalesce(lower(_n.prev2_w), '') <> all(array[{{ title_list }}]))
                    or lower(_n.prev_w) = any(array[{{ weekday_list }}, {{ lead_list }}])
                )
            ) as is_date_month,
            (
                _n.w ~ '^[AP][Mm]$'
                and _n.prev_w ~ '^[0-9]$'
                and (_n.next_w is null or _n.next_w !~ '^[[:upper:]]' or lower(_n.next_w) = any(array[{{ weekday_list }}]))
            ) as is_clock,
            (_n.w ~ '^(?:S[Tt]|N[Dd]|R[Dd]|T[Hh])$' and _n.prev_w ~ '^[0-9]$') as is_ordinal_suffix
        from nb as _n
    ),
    cal_next as (
        select _c.*, coalesce(lead(_c.is_date_month) over (order by _c.i), false) as next_is_date_month
        from cal as _c
    ),
    word as (
        select
            _n.i, _n.j, _n.w,
            lower(regexp_replace(_n.w, '{{ strip }}', '')) as lw,
            (
                select coalesce(bool_and(lower(regexp_replace(_p.part, '{{ strip }}', '')) = any({{ words }})), false)
                from unnest(string_to_array(_n.w, '-')) as _p(part)
                where _p.part ~ '^[[:upper:]]'
            )
            -- a hyphenated word with two name parts is a name ("Smith-Jones", "Henry-Walker", #3191), unless it is a whole
            -- government name of the state or sits in the meeting's own place text
            and not (
                (
                    select count(*)
                    from unnest(string_to_array(_n.w, '-')) as _p(part)
                    where _p.part ~ '^[[:upper:]]'
                      and lower(regexp_replace(_p.part, '{{ strip }}', '')) <> all(array[{{ never }}])
                ) >= 2
                and lower(regexp_replace(regexp_replace(_n.w, '{{ strip }}', ''), '-+', ' ', 'g')) <> all(coalesce({{ names }}, array[]::text[]))
                and position(lower(regexp_replace(_n.w, '-+', ' ', 'g')) in lower(coalesce({{ place_text }}, ''))) = 0
            ) as in_allow,
            (lower(regexp_replace(_n.w, '{{ strip }}', '')) = any(coalesce({{ nw }}, array[]::text[]))) as in_name,
            (
                (
                    (_n.prev_w is null or _n.prev_w ~ '^[.!?]$')
                    and coalesce(_n.next_w ~ '^[[:lower:]]', false)
                    and _n.w !~ '-'
                    -- the dot of a title or of an initial other than I ends no sentence (#3191): "Mrs. Madison said",
                    -- "Henry B. Lee and"
                    and not (
                        _n.prev_w = '.'
                        and (lower(coalesce(_n.prev2_w, '')) = any(array[{{ title_list }}]) or coalesce(_n.prev2_w, '') ~ '^[A-HJ-Z]$')
                    )
                )
                -- a date lead word right before a date month ("Since May 5th")
                or (_n.next_is_date_month and lower(_n.w) = any(array[{{ lead_list }}]))
            ) as opens_ok
        from cal_next as _n
        where _n.w ~ '^[[:upper:]]' and _n.w !~ '^I(?:(?:''|’)(?:m|ve|ll|d))?$'
          -- a date month, a clock AM/PM or an ordinal suffix is out of the check and ends a run (#3187)
          and not (_n.is_date_month or _n.is_clock or _n.is_ordinal_suffix)
    ),
    islands as (
        select _w.*, _w.j - row_number() over (order by _w.i) as grp from word as _w
    ),
    run as (
        select
            _i.grp,
            count(*)                                              as n,
            bool_and(_i.in_allow or _i.opens_ok or _i.in_name)       as all_safe,
            bool_and(_i.in_name or _i.lw = any(array[{{ civic }}])) as all_name,
            lower(regexp_replace(string_agg(_i.w, ' ' order by _i.i), '{{ strip }}', '')) as phrase,
            bool_or(_i.lw = any(array[{{ proof }}]))               as has_proof,
            bool_or(_i.lw = any(array[{{ strongproof }}]))         as has_strong_proof,
            bool_or(_i.lw = any(array[{{ placew }}]))              as has_place_word,
            count(*) filter (where _i.lw = any(array[{{ namelike }}])) as n_name_like,
            -- the run ends on a civic word ("Tuscaloosa County", not "County Commissioner Phil Campbell")
            ((array_agg(_i.lw order by _i.i desc))[1] = any(array[{{ civic }}])) as ends_civic,
            -- the words that are not civic words, in order: they must together be ONE government or place name
            coalesce(string_agg(_i.lw, ' ' order by _i.i) filter (where _i.lw <> all(array[{{ civic }}])), '') as remainder
        from islands as _i
        group by _i.grp
    ),
    run_judged as (
        select
            _r.grp, _r.n,
            (
                not _r.all_safe
                or (
                    _r.n > 1
                    -- a whole government name with no place word is a person's name as much as a town's ("Phil
                    -- Campbell", #3191), unless it is the meeting's own body or place
                    and not (
                        _r.phrase = any(coalesce({{ names }}, array[]::text[]))
                        and (_r.has_place_word or _r.remainder <> _r.phrase)
                    )
                    and _r.phrase <> all(array[{{ phrases }}])
                    and position(_r.phrase in lower(coalesce({{ place_text }}, ''))) = 0
                    -- official text only: a run of roster or heard names (name_words) is the official's own. A resident's
                    -- run of civic words alone may hold at most one name-like word (review of #3164, #3191: "Don Street")
                    and not (_r.all_name and cardinality(coalesce({{ nw }}, array[]::text[])) > 0)
                    and not (
                        -- local proof (#3162): a proof word counts only for the words left once the civic words are taken out
                        (_r.remainder = '' and _r.n_name_like <= 1)
                        -- a proof word clears the leftover words only after them: "Tuscaloosa City Council" is a body,
                        -- "County Commissioner Phil Campbell" and "Board Member Susan Moore" are a title and a name (#3191)
                        or (
                            _r.has_strong_proof
                            and (_r.ends_civic or _r.has_place_word)
                            and (
                                _r.remainder = any(coalesce({{ names }}, array[]::text[]))
                                or position(_r.remainder in lower(coalesce({{ place_text }}, ''))) > 0
                            )
                        )
                    )
                )
            ) as unsafe
        from run as _r
    ),
    wj as (
        select
            _i.i, _i.w, _i.grp, _r.n, _r.unsafe,
            -- a single letter is an initial and always flagged, except A (the article, never replaced: every spelling
            -- flagged is replaced everywhere in the text)
            (_i.lw = any(array[{{ never }}]) and _i.w !~ '^[B-HJ-Z]$')            as is_never,
            (_i.w ~ '^[B-HJ-Z]$')                                                as is_letter,
            (_r.n = 1 or _r.unsafe)                                              as is_unit,
            (_i.lw <> all(array[{{ never }}]) and not _i.in_name)                  as name_capable,
            (_i.lw <> all(array[{{ never }}]))                                   as name_word
        from islands as _i
        join run_judged as _r on _r.grp = _i.grp
    ),
    tk as (
        select
            _c.i, _c.w, _c.prev_w, _c.prev2_w, _c.next_w, _c.next2_w,
            (_f.i is not null)                       as is_word,
            coalesce(_f.is_unit, false)              as is_unit,
            coalesce(_f.name_capable, false)         as name_capable,
            coalesce(_f.name_word, false)            as name_word,
            coalesce(_f.unsafe and not _f.is_never, false) as flag_run,
            coalesce(_f.is_letter, false)            as is_letter
        from cal_next as _c
        left join wj as _f on _f.i = _c.i
    ),
    tk2 as (
        select
            _t.*,
            coalesce(lag(_t.is_unit) over (order by _t.i), false)  as prev_unit,
            coalesce(lead(_t.is_unit) over (order by _t.i), false) as next_unit
        from tk as _t
    ),
    -- what ends a name chain (#3191)
    brk as (
        select
            _t.*,
            (case
                when _t.is_word then not _t.is_unit                     -- a proven place run ends it
                -- "Henry I. Pruitt", "Henry I Walker", "Henry, I, Walker"
                when _t.w ~ '^I(?:(?:''|’)(?:m|ve|ll|d))?$' then not (
                    coalesce(_t.next_w, '') = '.'
                    or (_t.w = 'I' and (_t.prev_unit or coalesce(_t.next_w, '') = ','))
                )
                when _t.w ~ '^[[:alpha:]]' and _t.w ~ '^[[:upper:]]' then true   -- a date month, clock AM/PM, ordinal suffix
                when _t.w ~ '^[[:alpha:]]' then lower(_t.w) <> all(array[{{ particles }}])
                when _t.w ~ '^[0-9]$' then true
                when _t.w ~ '^[.!?]$' then not (
                    _t.prev_w = '.' or _t.next_w = '.'                                          -- an ellipsis
                    or (_t.w = '.' and (coalesce(_t.prev_w, '') ~ '^[[:upper:]]$'
                                        or lower(coalesce(_t.prev_w, '')) = any(array[{{ title_list }}])))  -- an initial or a title
                    or (_t.prev_unit and (_t.prev2_w is null or _t.prev2_w ~ '^[.!?]$'))      -- after a one-word sentence
                    or (_t.next_unit and (_t.next2_w is null or _t.next2_w ~ '^[.!?]$'))      -- before a one-word sentence
                )
                else false                                              -- any other mark, or a caption tag, joins
            end) as is_break
        from tk2 as _t
    ),
    chain as (
        select _b.*, sum(case when _b.is_break then 1 else 0 end) over (order by _b.i) as cid
        from brk as _b
    ),
    chain_n as (
        select _c.*,
            count(*) filter (where _c.is_unit and _c.name_word) over (partition by _c.cid)    as n_name,
            -- in official text a roster or heard official name counts, but a chain needs one other name word
            count(*) filter (where _c.is_unit and _c.name_capable) over (partition by _c.cid) as n_cap
        from chain as _c
    ),
    flagged as (
        select regexp_replace(_c.w, '{{ strip }}', '') as stem
        from chain_n as _c
        where _c.is_word
          and (
                _c.flag_run
                or (_c.is_unit and _c.n_name >= 2 and _c.n_cap >= 1 and (_c.name_word or _c.is_letter))
          )
    )
    select
        (
            (exists (select 1 from flagged) and {{ mr_check_text(expr) }} !~ '[[:lower:]]')
            -- the lower-case pronoun (not a stutter "i- i-" or a zone "i3")
            or exists (
                select 1 from nb as _t
                where _t.w ~ '^i(?:(?:''|’)(?:m|ve|ll|d))?$' and coalesce(_t.next_w, '') !~ '^[-0-9]'
                  and coalesce(_t.prev_w, '') <> '-'
            )
            -- (a mask from a first pass reads as a capitalised word here, so "My name is [name] and" passes the re-check)
            or regexp_replace(coalesce({{ expr }}, ''), '\[name\]', 'Xname', 'g') ~ '{{ cue }}'
            -- small capitals, modifier, superscript, circled or full-width letters: case can't be read
            or coalesce({{ expr }}, '') ~ '[\u0250-\u02ff\u1d00-\u1dbf\u2090-\u209c\u24b6-\u24e9\uff21-\uff5a]'
        ) as hold,
        array(select distinct _f.stem from flagged as _f where _f.stem <> '') as stems
    offset 0
)
{%- endmacro %}

{#- True when the text must be held back whole (a quote on the map, #3191 decision): some word is flagged or the scan
    holds it. Same arguments as mr_name_scan. -#}
{% macro mr_unsafe_capitals(expr, words, names, place_text, name_words=none) -%}
(select _s.hold or cardinality(_s.stems) > 0 from {{ mr_name_scan(expr, words, names, place_text, name_words) }} as _s)
{%- endmacro %}

{#- The text with every flagged word replaced by "[name]" (#3191); null when the scan holds it back whole. Every spelling
    flagged anywhere in the text is replaced everywhere in it, with an optional possessive, and a row of masks with only
    spaces, dots, dashes, quotes or an initial between them becomes one. The caller must still run mr_unsafe_capitals on
    the result and hold it back if that fails (the served text then passes the same check as a kept text). -#}
{% macro mr_redact_names(expr, words, names, place_text, name_words=none) -%}
{%- set collapse -%}\[name\](?:[[:space:]\u00a0\u1680\u2000-\u200d\u2028\u2029\u202f\u205f\u2060\u3000\ufeff]*[-.–—…''’"“”]*[[:space:]\u00a0\u1680\u2000-\u200d\u2028\u2029\u202f\u205f\u2060\u3000\ufeff]*\[name\]|[[:space:]\u00a0\u1680\u2000-\u200d\u2028\u2029\u202f\u205f\u2060\u3000\ufeff]+[[:upper:]]\.[[:space:]\u00a0\u1680\u2000-\u200d\u2028\u2029\u202f\u205f\u2060\u3000\ufeff]*\[name\])+{%- endset -%}
(select case
    when _s.hold then null
    when cardinality(_s.stems) = 0 then {{ expr }}
    else regexp_replace(
        regexp_replace(
            {{ expr }},
            '\m(?:' || (select string_agg(_u.x, '|' order by length(_u.x) desc, _u.x) from unnest(_s.stems) as _u(x))
                    || ')(?:(?:''|’)s?)?\M',
            {{ mr_name_mask() }}, 'g'),
        '{{ collapse }}', {{ mr_name_mask() }}, 'g')
 end
 from {{ mr_name_scan(expr, words, names, place_text, name_words) }} as _s)
{%- endmacro %}

{#- CTEs us_state, state_allow_names and state_allow (state_code, names text[], words text[]): the allowlist built from our own
    data (#3085): the names of governments in the state (jurisdictions) plus every US state name. Shared by the mart and
    the fixture test, so the test runs against the real allowlist. -#}
{% macro mr_state_allow_ctes() -%}
us_state as (
    select distinct lower(trim(state_name)) as nm from {{ ref('jurisdictions') }} where state_name is not null
),

state_allow_names as (
    select j.state_code, lower(trim(n.nm)) as nm
    from {{ ref('jurisdictions') }} as j
    cross join lateral (values (j.name), (j.display_name), (j.county_name),
                               (case when j.county_name is not null then j.county_name || ' county' end)) as n(nm)
    where j.state_code is not null and n.nm is not null
      and j.is_government  -- governments only (#3162): census county divisions and places bring in surnames
    union
    select sc.state_code, u.nm
    from (select distinct state_code from {{ ref('jurisdictions') }} where state_code is not null) as sc
    cross join us_state as u
),

-- materialized (#3675): aggregated once and read from its result, so a low row estimate for the outer side can't
-- turn it into a nested loop that re-runs the aggregate for every row
state_allow as materialized (
    -- safe words and whole phrases from our own data (#3085): the names of governments in the state plus every US state name
    select
        n.state_code,
        array_agg(distinct n.nm) as names,
        array(
            select distinct w.word
            from state_allow_names as n2
            cross join lateral regexp_split_to_table(n2.nm, '[^[:alpha:]''’]+') as w(word)
            where n2.state_code = n.state_code and w.word <> ''
        ) as words
    from state_allow_names as n
    group by n.state_code
)
{%- endmacro %}
