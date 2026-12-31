{#-
    unsafe_listing_pattern() (#5700): the words that keep a third party's listing off the site, api/content_safety.py's
    UNSAFE_PG_PATTERN, for a dbt model that takes in other people's titles. tests/test_archive_meetings_on_site_5700.py fails when
    the two differ.
-#}
{% macro unsafe_listing_pattern() -%}
\y(porn\w*|xxx|nsfw|nud(e|es|ity|ist|ists)|topless|strip ?(club|clubs|tease|per|pers|show)|striptease|sex (show|party|club|work|toys?)|sexually explicit|erotic\w*|escort (service|services|agency)|adult (entertainment|film|films|video|videos|only|store)|adults[ -]only|onlyfans|fetish\w*|bdsm|gore (film|films|movie|movies|video|videos|fest)|snuff film|how to (kill|hang) yourself|pro[ -]ana|white (power|pride)|online casino|free crypto|payday loans?)\y
{%- endmacro %}
