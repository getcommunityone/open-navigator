{#-
  #1846: privacy rule for AI headline text. Never tie a private person's home address to a record
  (AGENTS.md, Privacy). A house-number street address is a number, one to seven words, then a street
  suffix ("17 Constitution Road", "27 South 32nd Avenue"). Named public places with no house number
  ("Main Street", "Route 52", "City Hall") do not match and stay.

  street_address_pattern()      -> the Postgres ARE (use with the 'i' / 'gi' flag), also used by the
                                   no-address-served test so the rule and its check cannot drift.
  strip_street_address(expr)    -> expr with each address removed, a dangling preposition (at, on, for, near...) before it
                                   removed too, whitespace collapsed and trimmed.
  Over-stripping ("3 items for Maple Street") is accepted: privacy wins over fidelity.
-#}
{% macro street_address_pattern() -%}
{%- set suffix = '(street|st|avenue|ave|road|rd|drive|dr|lane|ln|boulevard|blvd|court|ct|way|place|pl|circle|cir|parkway|pkwy|highway|hwy|terrace|trail)' -%}
\m\d{1,6}[a-z]?(\s+(?!(?:and|or|the|for|to|of|at|on|in|a|an|with|from|acres?|miles?|feet|units?|lots?|percent|votes?|members?)\M)[a-z0-9'.-]+){1,7}\s+{{ suffix }}\M\.?
{%- endmacro %}

{% macro strip_street_address(expr) -%}
nullif(btrim(regexp_replace(
    regexp_replace({{ expr }}, '(\s+(at|on|for|near|of|to|in|by|from|with))?\s*{{ street_address_pattern() | replace("'", "''") }}', '', 'gi'),
    '\s{2,}', ' ', 'g')), '')
{%- endmacro %}
