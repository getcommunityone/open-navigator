{#
    Non-governing school / student event filter (#2021).

    Identifies school-district or school-titled recordings of student events
    (awards, banquets, graduations, recognitions, honors nights, homecomings,
    valedictorian luncheons, student sports/concerts, school weekly news/podcasts)
    while keeping real governing-body meetings (Board of Education / School Board /
    School Committee meetings, work sessions, subcommittees, city council, county
    boards, public hearings, oversight hearings).

    Uses PostgreSQL POSIX word boundaries (\y — never \b, which is backspace in Postgres).
    Keep identical to core_lib.privacy.names.student_event_sql_predicate().
#}
{% macro is_student_event_sql(title_expr, jurisdiction_type_expr='null', jurisdiction_name_expr='null') -%}
{%- set school_re = "(school|\\yisd\\y|\\yusd\\y|\\yhs\\y|\\ywhs\\y|\\ymhs\\y|\\ynhs\\y|\\ychs\\y|board\\s+of\\s+ed|school\\s+committee|\\yboe\\y|valedictorian|salutatorian|homecoming|varsity|\\yjv\\y|\\yprom\\y|pep\\s+rally|academic\\s+excellence|honors?\\s+night|senior\\s+night|spelling\\s+bee|student\\s+(?:awards?|recognition|showcase|spotlight|council|athlete|senate)|class\\s+of\\s+20[0-9][0-9])" -%}
{%- set event_re = "(banquet|graduati[a-z]*|commencement|baccalaureate|valedictorian|salutatorian|homecoming|honors?\\s+(?:night|banquet|convocation|ceremony|assembly)|awards?\\s+(?:concert|ceremony|night|banquet|showcase|luncheon|assembly|program)|recognition\\s+(?:banquet|ceremony|night|luncheon)|academic\\s+excellence|hall\\s+of\\s+fame|senior\\s+night|signing\\s+day|spelling\\s+bee|\\yprom\\y|talent\\s+show|pep\\s+rally|student\\s+(?:awards?|recognition|showcase|spotlight)|varsity\\s+(?:soccer|football|basketball|baseball|softball|volleyball|lacrosse|hockey|wrestling|track)|(?:high|middle)\\s+school\\s+(?:football|basketball|soccer|baseball|softball|volleyball|wrestling|championship|band|choir|chorus|orchestra|concert|musical|play\\y)|art\\s+contest\\s+awards|faculty\\s+awards|class\\s+of\\s+20[0-9][0-9]|weekly\\s+hot\\s+news|hot\\s+news\\s+weekly|weekly\\s+podcast)" -%}
{%- set meeting_re = "(board\\s+(?:of\\s+education\\s+(?:meeting|work\\s*session|workshop|retreat|special|regular|session)|meeting|work\\s*session|workshop|retreat|special|regular)|school\\s+(?:board|committee)\\s+(?:meeting|regular|special|session|workshop|work\\s*session)|subcommittee|city\\s+council|county\\s+(?:board|commission)|board\\s+of\\s+(?:supervisors|commissioners|aldermen|selectmen|trustees)|regular\\s+meeting|special\\s+meeting|work\\s*session|business\\s+meeting|public\\s+hearing|planning\\s+commission|town\\s+council|village\\s+board|joint\\s+meeting|oversight:)" -%}
(
    (
        {%- if jurisdiction_type_expr | lower != 'null' %}
        coalesce({{ jurisdiction_type_expr }}, '') = 'school_district'
        or {% endif -%}
        coalesce({{ title_expr }}, '') ~* '{{ school_re }}'
        {%- if jurisdiction_name_expr | lower != 'null' %}
        or coalesce({{ jurisdiction_name_expr }}, '') ~* '{{ school_re }}'
        {%- endif %}
    )
    and coalesce({{ title_expr }}, '') ~* '{{ event_re }}'
    and coalesce({{ title_expr }}, '') !~* '{{ meeting_re }}'
)
{%- endmacro %}
