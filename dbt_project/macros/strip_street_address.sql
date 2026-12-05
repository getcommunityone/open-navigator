{#-
  #1846: privacy rule for AI headline text. Never tie a private person's home address to a record
  (AGENTS.md, Privacy). The HOUSE NUMBER is what ties a place to a household, so only the number is
  removed; the street name and any preposition stay ("on 21 East Main Street Improvements" becomes
  "on East Main Street Improvements").

  street_address_pattern()   -> detector: a number, one to seven words, a street suffix. The
                                no-address-served test uses it so the rule and its check cannot drift.
  strip_street_address(expr) -> expr with
      1. the house number (a run such as "812 - 224", "115 through 185"; and "block" / "block of")
         dropped before a street name, in two passes so "15 W 383 61st Street" loses both numbers;
      2. a unit/suite/apt number after a street dropped;
      3. a trailing "and 371", "& 371" or ", 371" dropped (a second address cut off by the title limit;
         never a year).
  Left alone: "Route 52", "Highway 158", "73.29 acres", "3 items", and agenda labels ("item 8A",
  "no. 5", "case 12", "lot 4") that precede a street name.
-#}
{% macro _street_suffix() -%}
(street|st|avenue|ave|road|rd|drive|dr|lane|ln|boulevard|blvd|court|ct|way|place|pl|circle|cir|parkway|pkwy|highway|hwy|terrace|trail)
{%- endmacro %}

{% macro _street_word() -%}
(?!\d+[a-z]?\M)(?!(?:and|or|the|for|to|of|at|on|in|a|an|with|from|acres?|miles?|feet|units?|lots?|percent|votes?|members?)\M)[a-z0-9'.-]+
{%- endmacro %}

{% macro _not_label() -%}
(?<!#)(?<!item\s)(?<!items\s)(?<!no\.\s)(?<!no\s)(?<!number\s)(?<!section\s)(?<!article\s)(?<!case\s)(?<!lot\s)(?<!bill\s)(?<!district\s)
{%- endmacro %}

{% macro street_address_pattern() -%}
{{ _not_label() }}\m\d{1,6}[a-z]?(\s+{{ _street_word() }}){1,7}\s+{{ _street_suffix() }}\M\.?
{%- endmacro %}

{% macro _drop_house_number(x) -%}
regexp_replace({{ x }},
  '{{ _not_label() }}\m(?:\d{1,6}[a-z]?(?:\s*[,&-]\s*|\s+(?:and|through|thru|to)\s+|\s+))+(?:block\s+(?:of\s+)?)?((?:{{ _street_word() | replace("'", "''") }}\s+){1,7}{{ _street_suffix() }}\M\.?)',
  '\1', 'gi')
{%- endmacro %}

{% macro strip_street_address(expr) -%}
nullif(btrim(regexp_replace(
  regexp_replace(
    regexp_replace(
      {{ _drop_house_number(_drop_house_number(expr)) }},
      '(\m{{ _street_suffix() }}\M\.?),?\s+(?:(?:suite|ste|unit|apt|apartment)\.?\s*#?\s*|#\s*)\d{1,5}[a-z]?\M',
      '\1', 'gi'),
    '(?:\s+(?:and|&)\s+(?!(?:19|20)\d\d\M)\d{1,6}[a-z]?|\s*,\s*(?!(?:19|20)\d\d\M)\d{1,6}[a-z]?)(\.?)\s*$', '\1', 'i'),
  '\s{2,}', ' ', 'g')), '')
{%- endmacro %}
