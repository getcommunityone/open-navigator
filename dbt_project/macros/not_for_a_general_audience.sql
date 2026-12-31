{#
    Words that keep an item off a page made for everyone (AGENTS.md, "Content safety"; #5632): sexually explicit or
    violent material, and anything about a child or student, who is never named, quoted or tagged. It errs toward leaving
    an item out. Use case-insensitively: title ~* '{{ not_for_a_general_audience_regex() }}'.
#}
{% macro not_for_a_general_audience_regex() -%}
\m(porn\w*|burlesque|strip ?tease|strippers?|obscen\w*|erotic\w*|nude|nudity|sex(?:ual)? (?:acts?|abuse|assaults?|offen\w+|toys?)|rapes?|raped|molest\w*|incest|behead\w*|mutilat\w*|dismember\w*|suicides?|minor child\w*|juveniles?|expulsions?|expell?ed|student disciplin\w*)\M
{%- endmacro %}
