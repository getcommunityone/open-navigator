{% macro redact_person_names(text_expr) %}
{#-
    Private names and home addresses out of a stored excerpt (#1468), applied to the source text BEFORE ts_headline so
    the <mark> highlighting is computed on the redacted words. The SQL twin of core_lib.privacy.NameRedactor, which the
    API runs again on every excerpt it serves (with the roster officials kept); this pass covers the stored copy.

      - address masking synced with core_lib.privacy.names (#4617): personal cues ("i live at", "i live over at",
        "i live on", "i reside at", "i'm at", "i am at", "my address is", "home address is", "my home is at",
        "my house is at", "lives at", "residing at", "resides at", "address of"), prepositions "of / at / from / on",
        sign-up-sheet "Name, <address>", bare house-number addresses (excluding measurement/count words such as acres,
        homes, units), caption-split house numbers ("160. 60 Brierfield Avenue"), and the full 40-suffix street list.
        All addresses become "(address removed)" (#4420), and the mask ends at the street suffix so words and
        punctuation after the address stay (#4621);
      - a name after a strong cue ("my name is", "name's", "next speaker is", "speaker will be"): first word kept,
        middle words dropped, surname cut to its initial ("my name is Mary Ann Smith" -> "my name is Mary S.");
        lower-case captions keep a lower-case initial ("john s.");
      - a surname after Mr./Mrs./Ms./Dr./Miss -> its initial ("Mr. Smith" -> "Mr. S.").
    Function words after a cue ("my name is on the list") are left alone.

    Rules intentionally left to the API (core_lib.privacy.NameRedactor):
      - keeping business and public-place addresses (#4420, #4602): that check inspects the sentence window around
        each match, the capitalised words before the address, and home-word lookbehinds ("funeral home", "nursing
        home") that cannot safely run in an inline regexp_replace expression. Failing closed here prevents leaking a
        home address into the warehouse; the trade-off is that a business or meeting-notice address stored in
        trending_term_evidence stays "(address removed)" because the API reads the already-masked excerpt;
      - roster officials, public figures, weak/greeting name cues, bare-name shortening, school-board "[name]", and
        converting legacy "[address]" masks.
-#}
{%- set stop = "(?:and|i|from|with|of|in|on|at|to|the|a|an|is|not|going|here|there|speaking|calling|resident|live|living|spelled|listed|signed|up|for|but|so|who|that|this|uh|um)\\M" -%}
{%- set word = "[A-Za-z][A-Za-z''-]+" -%}
{%- set suffix_words = [
    'street', 'st', 'avenue', 'ave', 'road', 'rd', 'drive', 'dr', 'lane', 'ln', 'court', 'ct',
    'boulevard', 'blvd', 'way', 'place', 'pl', 'circle', 'cir', 'parkway', 'pkwy',
    'highway', 'hwy', 'terrace', 'ter', 'trail', 'trl', 'loop', 'run', 'pike',
    'square', 'sq', 'crossing', 'xing', 'cove', 'cv', 'ridge', 'point', 'pt', 'alley'
] -%}
{%- set street_suffix = '(?:' ~ (suffix_words | join('|')) ~ ')' -%}
{%- set ci_ns = namespace(words=[]) -%}
{%- for w in suffix_words -%}
  {%- set chars = namespace(s='') -%}
  {%- for ch in w -%}
    {%- set chars.s = chars.s ~ '[' ~ ch|upper ~ ch|lower ~ ']' -%}
  {%- endfor -%}
  {%- set ci_ns.words = ci_ns.words + [chars.s] -%}
{%- endfor -%}
{%- set street_suffix_ci = '(?:' ~ (ci_ns.words | join('|')) ~ ')' -%}
{%- set house_num = '\\d{1,6}(?:[.,]?\\s\\d{1,5})?[A-Za-z]?' -%}
{%- set street_name_word = '(?:(?!' ~ street_suffix ~ '\\M)[A-Za-z0-9.''’-]+|' ~ street_suffix ~ '(?=\\s+' ~ street_suffix ~ '\\M))' -%}
{%- set num_addr = house_num ~ '(?:\\s+' ~ street_name_word ~ '){0,4}\\s+' ~ street_suffix ~ '\\M' -%}
{%- set street_name_word_ci = '(?:(?!' ~ street_suffix_ci ~ '\\M)[A-Za-z0-9.''’-]+|' ~ street_suffix_ci ~ '(?=\\s+' ~ street_suffix_ci ~ '\\M))' -%}
{%- set num_addr_ci = house_num ~ '(?:\\s+' ~ street_name_word_ci ~ '){0,4}\\s+' ~ street_suffix_ci ~ '\\M' -%}
{%- set not_street_word = '(?!(?:acres?|feet|foot|miles?|megawatts?|mw|gallons?|on|of|the|from|to|at|and|in|near|off|along|by|units?|homes?|houses?|people|jobs|years?|percent|minutes?|trucks?|lanes?)\\M)' -%}
{%- set bare_street_word = not_street_word ~ '(?:(?!' ~ street_suffix ~ '\\M)[A-Za-z][A-Za-z''’-]*|' ~ street_suffix ~ '(?=\\s+' ~ street_suffix ~ '\\M))' -%}
regexp_replace(
  regexp_replace(
    regexp_replace(
      regexp_replace(
        regexp_replace(
          regexp_replace(
            coalesce({{ text_expr }}, ''),
            '(\m(?:i\s+live\s+(?:over\s+)?at|i\s+live\s+on|i\s+reside\s+at|i''m\s+at|i\s+am\s+at|my\s+address\s+is|(?:my\s+)?home\s+address\s+is|my\s+home\s+is\s+at|my\s+house\s+is\s+at|lives?\s+at|residing\s+at|resides\s+at|address\s+of)[,:]?\s+)(?:{{ num_addr }}|\d{1,6}[A-Za-z]?(?:\s+(?!(?:and|i)\M)(?!{{ street_suffix }}\M)[A-Za-z][A-Za-z''’-]*){1,4})',
            '\1(address removed)', 'gi'),
          '(\m(?:of|at|from|on)\s+){{ num_addr }}',
          '\1(address removed)', 'gi'),
        '((?:\m[A-Z][a-z''’-]+|\m[A-Z]\.),\s+){{ num_addr_ci }}',
        '\1(address removed)', 'g'),
      '\m{{ house_num }}\s+(?:(?:[NSEW]\.?|north|south|east|west)\s+)?(?:{{ bare_street_word }}\s+){1,4}{{ street_suffix }}\M',
      '(address removed)', 'gi'),
    '(\m(?:my\s+name\s+is|my\s+name''s|name\s+is|next\s+speaker\s+is|speaker\s+is|speaker\s+will\s+be)[,:]?\s+(?:(?:uh|um)[,.]?\s+)?)(?!{{ stop }})({{ word }})(?:\s+(?!{{ stop }}){{ word }}){0,2}\s+(?!{{ stop }})([A-Za-z])[A-Za-z''-]+',
    '\1\2 \3.', 'gi'),
  '(\m(?:Mr|Mrs|Ms|Dr|Miss)\.?\s+)([A-Z])[A-Za-z''-]+\.?',
  '\1\2.', 'g')
{% endmacro %}
