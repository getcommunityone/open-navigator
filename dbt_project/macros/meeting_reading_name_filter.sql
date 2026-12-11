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
    and "Aye.", which are no one's name. -#}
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
  'exactly','perfect','president','councilor','councilors'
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
{%- set tagw = mr_caption_tag_words() | join('|') -%}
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

{#-
    True when the quote holds a capitalised word that is NOT provably safe (so the quote must be held back).
    expr   : the contact-scrubbed quote.
    name_words : optional text[] of lower-case roster and heard official names (official quotes only, #3162); a run made
             only of these and civic words is the official's own name and passes.
    words  : text[] of lower-case safe words (civic list + US state names + the meeting state's government names + the
             meeting's body and place words).
    names  : text[] of lower-case whole phrases that are a government or state name in the meeting's state.
    place_text : text the meeting named as its body and place (null ok); a run found inside it is a named body.
    Safe means, for each capitalised word (the word "I" and its contractions are always safe):
      (b) it opens a sentence (or the quote) and the next token is a lower-case word;
      (c) it is on `words` (a possessive 's is ignored; each part of a hyphenated word is checked);
      (d) in a run of two or more capitalised words in a row, EVERY word must pass (c), and the run must also be proven a
          place or body, LOCALLY (#3162): the whole run is a phrase in `names` or mr_civic_phrases() or sits inside
          place_text; or it holds a proof word and the words left once the civic words are taken out are one whole
          entry in `names` or sit inside place_text (a run of civic words only passes on its proof word). A street-type
          proof word (mr_street_proof_words) does not clear a leftover word. "Jane Montgomery" fails (Jane);
          "Virginia Washington" fails (two state names, no proof); "Margaret Allen District" fails (margaret allen is
          not a government); "Tuscaloosa City Council" passes (tuscaloosa is a government).
    Commas, colons, semicolons, dashes, digits, brackets, slashes, ampersands and quotes all end a run, and a word before one is not sentence-initial-safe ("Mary, I live ...").
    Dates, times and caption tags (#3187): the check reads mr_check_text(expr) (caption tags such as "[Music]" taken out),
    and a month inside a date, AM/PM after a clock time and a capitalised ordinal suffix are out of the check (see the
    cal CTE); a tag inside the quote is a mark that does not split a run. A month that is not provably in a date is checked like any other word, so "April Jones" is held back.
-#}
{% macro mr_unsafe_capitals(expr, words, names, place_text, name_words=none) -%}
{%- set nw = name_words if name_words else 'array[]::text[]' -%}
{#- Tokens: a word (a hyphen or apostrophe inside it stays in it), the sentence punctuation, and ANY other single mark
    (dash, en/em dash, digit, bracket, slash, ampersand, quote). Every one of them ends a run (#3162). -#}
{#- A no-break, thin or zero-width space is a space, not a mark: as a mark it would split "Henry Walker" into two lone,
    allowlisted words (review of #3164). -#}
{%- set tokpat -%}[[:alpha:]](?:[[:alpha:]''’-]*[[:alpha:]''’])?|[.!?,;:]|[^[:alpha:][:space:].!?,;:\u00a0\u1680\u2000-\u200d\u2028\u2029\u202f\u205f\u2060\u3000\ufeff]{%- endset -%}
{%- set strip -%}(?:''|’)s?${%- endset -%}
{%- set proof = mr_run_proof_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set strongproof = mr_run_proof_words() | reject('in', mr_street_proof_words()) | map('tojson') | join(',') | replace('"', "'") -%}
{%- set civic = (mr_civic_words() + mr_run_proof_words()) | map('tojson') | join(',') | replace('"', "'") -%}
{%- set phrases = mr_civic_phrases() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set month_list = mr_month_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set weekday_list = mr_weekday_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set lead_list = mr_date_lead_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set title_list = mr_title_abbrev_words() | map('tojson') | join(',') | replace('"', "'") -%}
{%- set ordinal_list = mr_ordinal_words() | map('tojson') | join(',') | replace('"', "'") -%}
exists (
    with tok as (
        select _m.t[1] as w, _m.i
        from regexp_matches({{ mr_check_text(expr) }}, '{{ tokpat }}', 'g') with ordinality as _m(t, i)
    ),
    nb as (
        select _t.i, _t.w,
               lag(_t.w) over (order by _t.i)     as prev_w,
               lag(_t.w, 2) over (order by _t.i)  as prev2_w,
               lead(_t.w) over (order by _t.i)    as next_w,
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
            ) as in_allow,
            (lower(regexp_replace(_n.w, '{{ strip }}', '')) = any(coalesce({{ nw }}, array[]::text[]))) as in_name,
            (
                ((_n.prev_w is null or _n.prev_w ~ '^[.!?]$') and coalesce(_n.next_w ~ '^[[:lower:]]', false) and _n.w !~ '-')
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
            -- the words that are not civic words, in order: they must together be ONE government or place name
            coalesce(string_agg(_i.lw, ' ' order by _i.i) filter (where _i.lw <> all(array[{{ civic }}])), '') as remainder
        from islands as _i
        group by _i.grp
    )
    select 1 from run as _r
    where not _r.all_safe
       or (
            _r.n > 1
            and _r.phrase <> all(coalesce({{ names }}, array[]::text[]))
            and _r.phrase <> all(array[{{ phrases }}])
            and position(_r.phrase in lower(coalesce({{ place_text }}, ''))) = 0
            -- official quotes only: a run of roster or heard names (name_words) is the official's own. A resident's run of
            -- civic words alone still needs its proof word (review of #3164).
            and not (_r.all_name and cardinality(coalesce({{ nw }}, array[]::text[])) > 0)
            and not (
                -- local proof (#3162): a proof word counts only for the words left once the civic words are taken out
                (_r.remainder = '' and _r.has_proof)
                or (
                    _r.has_strong_proof
                    and (
                        _r.remainder = any(coalesce({{ names }}, array[]::text[]))
                        or position(_r.remainder in lower(coalesce({{ place_text }}, ''))) > 0
                    )
                )
            )
       )
)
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

state_allow as (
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
