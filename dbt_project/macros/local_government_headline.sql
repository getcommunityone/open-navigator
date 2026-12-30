{#
    Is this headline about a local government acting? A free word rule for headlines Jev has not answered (#5673):
    Jev's paid screen is past its monthly limit, so a nightly run can't ask it. A Jev answer, when there is one, wins
    (place_local_news). True needs one of the "says it" patterns and none of the "rules it out" patterns. Leaving a
    government story out is better than showing a football story as government news, so it is strict.

    Against the 98,063 headlines Jev had answered on 2026-12-30: precision 0.91 (of the headlines the rule takes, Jev
    also said yes to 91 in 100), recall 0.35 (it takes 35 in 100 of Jev's yeses). On the held-out half that was not
    used to write it: precision 0.90, recall 0.33. On local news sites alone (80,270): precision 0.89, recall 0.34.
    How to measure it again: web_docs/docs/data-sources/local-news-nightly.md.

    `title` is a SQL text expression. POSIX regex: \m and \M are the start and end of a word.
#}
{% macro local_government_headline(title) -%}
{%- set body -%}
(city council|town council|county council|borough council|village council|parish council|metro council|council|councilors|council ?members|county commission(ers)?|city commission(ers)?|parish commission(ers)?|commissioners|county board|town board|village board|city board|board of (supervisors|commissioners|aldermen|selectmen|education|trustees|estimate|finance|zoning appeals|adjustment)|supervisors|school board|school committee|selectboard|select board|selectmen|aldermen|planning (commission|board)|zoning (board|commission))
{%- endset -%}
{%- set act -%}
(approves?|approved|votes?|voted|voting|passes|passed|adopts?|adopted|oks|ok''?d|okays?|rejects?|rejected|den(y|ies|ied)|tables|tabled|considers?|considering|weighs?|hears|delays?|delayed|postpones?|postponed|discuss(es|ed)?|advances?|greenlights?|adopting|approving|gives? (initial |final |preliminary )?(ok|approval|nod|green light)|moves? forward|agrees?|awards?|sets|amends?|extends?|bans?|reviews?|enacts?|overrides?|vetoes|reverses|eyes|mulls|backs|moves|proposes|takes up|meets|debates|to address|forms|plans|holds?|wants)
{%- endset -%}
{%- set strong -%}
(ordinances?|rezon(e|es|ed|ing)|zoning|public hearings?|tax levy|millage|annex(es|ed|ation)?|city council|county council|town council|county commission(ers)?|planning (commission|board)|zoning board|select ?board|town meeting|board of (supervisors|aldermen|selectmen))
{%- endset -%}
(
    {{ title }} ~* (
        -- a government word that is enough by itself
        '\m{{ strong }}\M'
        -- a government body, then what it did, within 40 characters
        || '|\m{{ body }}\M.{0,40}\m{{ act }}\M'
        -- a city, county or town that acted ("County approves")
        || '|\m(city|county|town|village|borough|township|parish)( of [a-z.''-]+)? (approves|adopts|passes|oks|rejects|denies|tables|votes|to consider|considers|to vote|delays|postpones|awards)\M'
        -- a board that acted
        || '|\mboard (approves|approved|votes|voted|oks|adopts|passes|rejects|tables|denies|considers|hears|reviews|discusses|delays|weighs|to (vote|consider|discuss|review|hear|decide))\M'
        -- a school district that acted
        || '|\m(isd|school district|public schools|schools) (approves|adopts|votes|oks|passes|rejects|considers|to consider|to vote)\M'
        -- a budget being drafted or heard
        || '|\m(proposed|preliminary|tentative|draft|final|[0-9]{4}) budget\M|\mbudget (hearing|workshop)\M'
        -- land use business
        || '|\m(planners|subdivision|site plan|variance|special use permit|comprehensive plan)\M'
    )
    and {{ title }} !~* (
        -- sport
        '\m(football|basketball|baseball|softball|soccer|volleyball|hockey|golf|wrestling|tennis|athletics?|quarterback|touchdown|tournament|championship|playoffs?|semifinals?|bowl game|games?|coach(es)?)\M'
        -- clubs and associations
        || '|\m(student council|arts council|(security|executive|national) council|council (of|on|for)|chamber of commerce|supreme court|congress|senate)\M'
        -- state bodies, companies and hospitals
        || '|\m(state( [a-z]+)? (board|commission|council)|(public service|utilities|trade|securities|parole|gaming|lottery) commission|hospital board|hoa|homeowners|shareholders?|merger|dividend)\M'
        -- university boards
        || '|\m(university|MSU|LSU|UA)\M.*\m(trustees|regents|board)\M|\m(trustees|regents)\M.*\m(university|college|stadium)\M'
        -- commentary
        || '|^(column|editorial|op-ed|opinion|guest (column|essay|editorial|opinion)|letters? to the editor|letter|my view|commentary)\M'
        -- news about the members, not an act of the body
        || '|\m(honou?r(s|ed)?|joins?|sworn|swears|re-?elect(s|ed|ion)?|elected|election results|run(s|ning)? for|candida(te|cy|tes)|retir(es|ing|ement)|welcomes?|farewell)\M'
    )
)
{%- endmacro %}
