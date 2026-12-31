{#
    Is this headline about a road, a public building or a service a local government runs? (#5823) A second free word
    rule beside local_government_headline, for headlines Jev has not answered: that one takes only a council, board or
    town deciding something, so a bridge replacement, a county warm shelter or an animal shelter reopening was left out.

    Jev was asked a narrower question ("is a local government acting?"), so its answers can't grade this rule. The 66
    headlines it adds on the half of the 98,063 not used to write it were read by hand on 2026-12-30: 4 were a charity's
    or a state agency's work, and the rest were a local government's works or services.
    web_docs/docs/data-sources/local-news-nightly.md.

    Sport, crime, business, faith, charity, campaign and opinion headlines are left out. `title` is a SQL text expression.
#}
{% macro local_public_service_headline(title) -%}
{%- set works -%}
(bridge|road|roads|street|streets|highway|interchange|intersection|sidewalks?|sewer|water (main|line|system|plant|tower)|stormwater|drainage|landfill|culvert)
{%- endset -%}
{%- set work -%}
(replacement|construction|repairs?|repaving|resurfacing|paving|widening|reconstruction|rehabilitation|improvements?|upgrades?|expansion)
{%- endset -%}
{%- set does -%}
(provides|opens|reopens|closes|launches|installs|starts|plans|seeks|extends|expands|repairs|replaces)
{%- endset -%}
(
    {{ title }} ~* (
        -- public works, and that they start, go on or end
        '\m{{ works }} {{ work }}\M.{0,40}\m(starts?|begins?|set to|scheduled|completed?|continues?|underway|project)\M'
        || '|\m(starts?|begins?|to begin|completes?|continues?)\M.{0,60}\m{{ works }} {{ work }}\M'
        -- a city, town or county that provides something ("Tuscaloosa County Provides Warm Shelter")
        || '|^(city|town|village|borough|township)( of [a-z.''-]+( [a-z.''-]+)?)? {{ does }}\M'
        || '|(^|[^-])\mcounty {{ does }}\M'
        -- the animal shelter, and warm and cool shelters
        || '|\manimal (shelter|services|control)\M.{0,40}\m(reopens?|closes?|closed|opens?|capacity|waives?)\M'
        || '|\m(warming|cooling) (shelters?|centers?)\M.{0,40}\m(opens?|opening|open|available)\M'
        || '|\m(opens?|provides?)\M.{0,20}\m(warming|cooling|warm) (shelters?|centers?)\M'
    )
    and {{ title }} !~* (
        -- sport and games
        '\m(football|basketball|baseball|softball|soccer|volleyball|hockey|golf|wrestling|tennis|athletics?|tournament|championship|playoffs?|games?|coach(es)?|season|loss|win|title|league|opener)\M'
        -- crime, deaths and courts: a person's story, not a public service
        || '|\m(man|woman|teen|suspects?|arrest(s|ed)?|charged|killed|dies|dead|death|crash(es)?|shooting|homicide|murder|tips|sheriff|police|deput(y|ies)|sues?|lawsuit)\M'
        -- business, faith, charity, parties and private property
        || '|\m(fair|festival|parade|contest|restaurant|store|brewery|church|museum|hospital|medical|humane society|salvation army|foundation|mission|property|homes?|merger|dividend|hoa|homeowners)\M'
        -- candidates and members, commentary
        || '|\m(re-?elect(s|ed|ion)?|elected|election results|run(s|ning)? for|candida(te|cy|tes))\M'
        || '|^(column|editorial|op-ed|opinion|guest (column|essay|editorial|opinion)|letters? to the editor|letter|my view|commentary)\M'
    )
)
{%- endmacro %}
