{#-
    Name filter for served Pass 2 quotes (#3085, parent #3076). A SQL port of the patterns in
    packages/llm/src/llm/gemini/pass2_review.py (scrub, shorten_names), plus the names the transcript heard.
    Privacy over completeness: after the cuts, a quote that still holds a capitalised run of two or more words the
    filter cannot prove is a title, a body, a place or an official is held back (not served).
    Regexes are Postgres ARE. Pattern text sits in set-blocks so Jinja does not read backslashes.
-#}

{% macro mr_ci(words) -%}
{%- for w in words -%}[{{ w[0] | upper }}{{ w[0] | lower }}]{{ w[1:] }}{{ '|' if not loop.last }}{%- endfor -%}
{%- endmacro %}

{#- Capitalised words that are not part of a name (titles, fillers, days, months, states). Lower case. -#}
{% macro mr_not_name_words() -%}
{{ return([
  'i','and','or','but','the','a','an','of','in','on','at','to','for','from','with','by','here','not','very','so',
  'just','also','really','sure','concerned','strong','strongly','opposed','against','glad','happy','proud','grateful',
  'sorry','afraid','asking','speaking','calling','representing','retired','totally','completely','absolutely',
  'deeply','truly','honored','pleased','worried','tired','angry','upset','thankful','requesting','urging','please',
  'thank','thanks','good','evening','morning','afternoon','hello','hi','yes','no','okay','ok','today','tonight','now',
  'again','still','only','one','two','three','first','last','new','old','big','small','all','every','your','our','my',
  'holy','pro','tem','public','catholic','christmas','easter','thanksgiving','monday','tuesday','wednesday','thursday',
  'friday','saturday','sunday','is','january','february','march','april','may','june','july','august','september',
  'october','november','december','mr','mrs','ms','dr','rev','pastor','reverend','chairman','chairwoman','chair',
  'chairperson','mayor','council','councilman','councilwoman','councilmember','commissioner','commissioners',
  'members','member','vice','president','director','manager','attorney','clerk','chief','judge','sheriff','sergeant',
  'officer','superintendent','supervisor','representative','senator','north','south','east','west','northern',
  'southern','eastern','western','alabama','georgia','texas','virginia','ohio','michigan','arizona','indiana','iowa',
  'florida','california','tennessee','kentucky','mississippi','louisiana','missouri','nevada','oregon','washington',
  'we','you','they','he','she','it','this','that','these','those','there','what','when','where','why','how','who',
  'if','as','be','do','don','can','will','would','should','could','let','also','well','um','uh','sir','madam'
]) }}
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

{#- Last words that are also common surnames ("Corin Park", "Mary Church"): they prove a place only when the run is a
    body or place the meeting named, has three or more words (not counting a capital that only starts a sentence), or follows "the". Lower case. -#}
{% macro mr_surname_like_words() -%}
{{ return(['lake','power','bank','chapel','court','circle','place','park','hall','way','lane','church','mayor',
  'manager','staff','clerk']) }}
{%- endmacro %}

{#- Titles and honorifics: they never count toward the three-word rule and never prove a place. Lower case. -#}
{% macro mr_title_words() -%}
{{ return(['mr','mrs','ms','dr','rev','pastor','reverend','mayor','chairman','chairwoman','chair','chairperson',
  'councilman','councilwoman','councilmember','commissioner','president','vice','director','manager','attorney',
  'clerk','chief','judge','sheriff','sergeant','officer','superintendent','supervisor','representative','senator',
  'sir','madam','pro','tem']) }}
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
    Cut private names to "First L.": the names the transcript heard for the meeting's non-official speakers
    (full_alt: regex alternation of heard full names, sur_alt: alternation of heard surnames; either may be null),
    then the pattern rules (introductions, greetings, before an address, the name that opens a quote, relations,
    letter-by-letter spellings). expr is already scrubbed. heard_only=true runs only the heard-name cuts (for official and
    staff quotes, whose own names stay but a resident a chair called by name does not).
-#}
{% macro mr_cut_names(expr, full_alt, sur_alt, heard_only=false) -%}
{%- set m0 = 'chr(57344)' -%}
{%- set m1 = 'chr(57345)' -%}
{%- set m2 = 'chr(57346)' -%}
{%- set m3 = 'chr(57347)' -%}
{%- set tok -%}[[:upper:]][[:alpha:]''’-]+{%- endset -%}
{%- set ini -%}[[:upper:]]\.{%- endset -%}
{%- set wrd -%}[[:alpha:]''’-]*{%- endset -%}
{%- set ns_words = mr_ci(mr_place_suffix_words() | map('capitalize') | list) -%}
{%- set nn_words = mr_ci(mr_not_name_words()) -%}
{#- first + optional middle(s) + last, never a place or a non-name word; groups 1 (first) and 2 (last initial) -#}
{%- set n2 -%}(?!(?:{{ nn_words }})\M)({{ tok }})(?!\s+(?:{{ ns_words }})\M)(?:\s+(?:{{ ini }}|{{ tok }})){0,2}\s+(?!(?:[Jj]r|[Ss]r|II|III|IV)\M)([[:upper:]]){{ wrd }}(?:\s+(?:[Jj]r|[Ss]r|II|III|IV)\M\.?)?{%- endset -%}
{%- set intro -%}(\m(?:[Mm]y\s+name(?:''s|’s|\s+is)|[Nn]ame(?:''s|’s|\s+is)|I\s+am|I''m|I’m|[Tt]his\s+is|I\s+go\s+by|[Cc]all\s+me)\s+(?:(?:Dr|Mr|Mrs|Ms|Rev|Pastor)\.?\s+)?){{ n2 }}{%- endset -%}
{%- set intro_lower -%}(\m[Mm]y\s+name(?:''s|’s|\s+is)\s+)(?!(?:not|a|an|the|very|just|so|really)\M)([[:lower:]][[:alpha:]]*)(?:\s+[[:alpha:]]\.?)?\s+([[:alpha:]])[[:alpha:]''’-]*{%- endset -%}
{%- set lastname -%}(\m(?:[Mm]y\s+last\s+name\s+is|[Mm]y\s+surname\s+is|[Ll]ast\s+name''s)\s+)([[:upper:]]){{ wrd }}{%- endset -%}
{%- set rel_pre -%}\m(?:[Mm]y|[Oo]ur)\s+{%- endset -%}
{%- set rel_child -%}(\m(?:[Mm]y|[Oo]ur)\s+(?:son|daughter|child|kid|grandson|granddaughter|grandchild|nephew|niece)\s+){{ tok }}(?:\s+(?:{{ ini }}|{{ tok }})){1,2}{%- endset -%}
{%- set rel_adult -%}(\m(?:[Mm]y|[Oo]ur)\s+(?:neighbou?rs?|husband|wife|friend|partner|fianc[eé]e?|boyfriend|girlfriend|mother|father|mom|dad|brother|sister|cousin|aunt|uncle|grandmother|grandfather|co-?worker|colleague)\s+){{ n2 }}{%- endset -%}
{%- set greet -%}(\m(?:[Gg]ood\s+(?:evening|morning|afternoon|day)|[Hh]ello|[Hh]i|[Hh]ey|[Gg]reetings|[Hh]owdy|[Tt]hank\s+you|[Tt]hanks|Mr\.?\s+Chair(?:man)?|Madam\s+Chair|Mister\s+Chair(?:man)?|[Mm]ayor|[Cc]hairman|[Cc]hairwoman|[Cc]ommissioners|[Nn]ame:?)(?:\s+(?:[Ee]verybody|[Ee]veryone|[Aa]ll|[Cc]ouncil|[Cc]ommissioners|[Mm]embers|[Aa]gain|[Tt]here))?\s*[,.!:;-]?\s+){{ n2 }}(?=\s*[,.;!?]|\s*$|\s+from\s+[[:upper:]]){%- endset -%}
{%- set before -%}(){{ n2 }}(?=(?:[,.;]|\s+(?:of|at|-|–|—))?\s*(?:[0-9]|\[(?:address|phone|email) removed\])|\s+here\M|\s+speaking\M|\s+is\s+my\s+name|,?\s+(?:a\s+)?resident\s+of\M|,?\s+(?:and\s+)?I\s+live\M){%- endset -%}
{%- set opens -%}^([^[:alnum:]]*(?:(?:[Yy]es|[Yy]eah|[Yy]ep|[Uu]m+|[Uu]h+|[Oo]kay|[Oo]k|[Ss]o|[Ww]ell|[Aa]lright)\s*[,.!]?\s+)*){{ n2 }}(?=\s*[,.:](?![[:alnum:].])){%- endset -%}
{%- set spelled -%}\m[A-Za-z](?:-[A-Za-z]){2,}\M(?:\s+[A-Za-z](?:-[A-Za-z]){1,}\M)*{%- endset -%}
{%- set e1 -%}regexp_replace({{ expr }}, '{{ spelled }}', '[spelled name removed]', 'g'){%- endset -%}
{%- set e2 -%}regexp_replace({{ e1 }}, '{{ rel_child }}', '\1[name removed]', 'g'){%- endset -%}
{%- set e3 -%}regexp_replace({{ e2 }}, '{{ rel_adult }}', '\1\2 \3.', 'g'){%- endset -%}
{%- set e4 -%}regexp_replace({{ e3 }}, '{{ intro }}', '\1\2 \3.', 'g'){%- endset -%}
{%- set e5 -%}regexp_replace({{ e4 }}, '{{ intro_lower }}', '\1\2 \3.', 'g'){%- endset -%}
{%- set e6 -%}regexp_replace({{ e5 }}, '{{ lastname }}', '\1\2.', 'g'){%- endset -%}
{%- set e7 -%}regexp_replace({{ e6 }}, '{{ greet }}', '\1\2 \3.', 'g'){%- endset -%}
{%- set e8 -%}regexp_replace({{ e7 }}, '{{ before }}', '\1\2 \3.', 'g'){%- endset -%}
{%- set e9 -%}regexp_replace({{ e8 }}, '{{ opens }}', '\1\2 \3.', 'g'){%- endset -%}
{%- set e9in = expr if heard_only else e9 -%}
{#- heard full names: mark, then cut each marked run to first name + last initial -#}
{%- set e10 -%}case when {{ full_alt }} is null then {{ e9in }} else
  regexp_replace(regexp_replace({{ e9in }},
    '\m(' || {{ full_alt }} || ')\M', {{ m0 }} || '\1' || {{ m1 }}, 'gi'),
    {{ m0 }} || '([^[:space:]' || {{ m1 }} || ']+)(?:\s+[^' || {{ m1 }} || ']*)?\s+([^[:space:]' || {{ m1 }} || '])[^[:space:]' || {{ m1 }} || ']*' || {{ m1 }},
    '\1 \2.', 'g') end{%- endset -%}
{#- heard surnames alone (capitalised): mark, then cut to the initial, except before a place word -#}
{%- set e11 -%}case when {{ sur_alt }} is null then {{ e10 }} else
  regexp_replace(regexp_replace({{ e10 }},
    '\m(' || {{ sur_alt }} || ')\M(?!\s+(?:{{ ns_words }})\M)', {{ m2 }} || '\1' || {{ m3 }}, 'g'),
    {{ m2 }} || '(.)[^' || {{ m3 }} || ']*' || {{ m3 }}, '\1.', 'g') end{%- endset -%}
{#- a cut that met an existing full stop ("Jane D.." ) keeps one -#}
regexp_replace({{ e11 }}, '(\s[[:upper:]]\.)\.+', '\1', 'g')
{%- endmacro %}

{#-
    True when the cut quote still holds a capitalised run of two or more words (a possible name) that is not
    provably a title/filler run, a place or body (last word a place word), a body or place the meeting named,
    or an official (regex alternation, may be null).
-#}
{% macro mr_unproven_run(expr, official_alt, place_text) -%}
{%- set run -%}\m(?!I(?:''|’)(?:m|ve|ll|d)\M)[[:upper:]][[:alpha:]''’-]+(?:\s+(?:[[:upper:]]\.\s+)*[[:upper:]][[:alpha:]''’-]+)+{%- endset -%}
exists (
    select 1
    from regexp_matches({{ expr }}, '{{ run }}', 'g') as _m(r)
    where not (
        -- every word is a title, filler, day, month, state or place word
        not exists (
            select 1
            from unnest(regexp_split_to_array(lower(regexp_replace(_m.r[1], '(''|’)(?:s|m|ve|ll|d|re)\M', '', 'g')), '\s+')) as _w(w)
            where regexp_replace(_w.w, '\.$', '') <> all (array[{{ (mr_not_name_words() + mr_place_suffix_words()) | map('tojson') | join(',') | replace('"', "'") }}])
        )
        -- the run ends in a place, body or company word ("Tuscaloosa County", "Alabama Power's")
        or regexp_replace(lower(regexp_replace(_m.r[1], '^.*\s', '')), '(''|’)s$', '') = any(array[{{ mr_place_suffix_words() | map('tojson') | join(',') | replace('"', "'") }}])
        -- a surname-like last word ("Park", "Church") proves a place only after "the" or in a run of three or more words
        or (
            regexp_replace(lower(regexp_replace(_m.r[1], '^.*\s', '')), '(''|’)s$', '') = any(array[{{ mr_surname_like_words() | map('tojson') | join(',') | replace('"', "'") }}])
            and (
                (
                    -- three or more words, not counting initials, titles or a capital that only starts a sentence ...
                    (
                        select count(*) from unnest(regexp_split_to_array(_m.r[1], '\s+')) as _c(w)
                        where lower(regexp_replace(_c.w, '\.$', '')) !~ '^[a-z]$'
                          and lower(regexp_replace(_c.w, '\.$', '')) <> all(array[{{ mr_title_words() | map('tojson') | join(',') | replace('"', "'") }}])
                    ) - (case when {{ expr }} ~ ('(?:^|[.!?]\s+)' || regexp_replace(_m.r[1], '([^[:alnum:][:space:]])', '\\\1', 'g')) then 1 else 0 end) >= 3
                    -- ... and a word before the last that is a filler, place or body word ("First Baptist Church"), so a
                    -- first, middle and last name never passes
                    and exists (
                        select 1
                        from unnest(regexp_split_to_array(_m.r[1], '\s+')) with ordinality as _p(w, i)
                        where _p.i < array_length(regexp_split_to_array(_m.r[1], '\s+'), 1)
                          and lower(regexp_replace(_p.w, '\.$', '')) = any(array[{{ (mr_not_name_words() + mr_place_suffix_words()) | reject('in', mr_title_words()) | map('tojson') | join(',') | replace('"', "'") }}])
                    )
                )
                or {{ expr }} ~* ('\mthe\s+' || regexp_replace(_m.r[1], '([^[:alnum:][:space:]])', '\\\1', 'g'))
            )
        )
        -- the meeting named it as its body or place
        or position(lower(_m.r[1]) in lower(coalesce({{ place_text }}, ''))) > 0
        -- an official the roster or the transcript heard as an official
        or ({{ official_alt }} is not null and _m.r[1] ~* ('^(?:' || {{ official_alt }} || ')$'))
    )
)
{%- endmacro %}
