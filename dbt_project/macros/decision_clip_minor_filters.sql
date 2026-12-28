{#-
    The words that hold a decision clip out (#5432; AGENTS.md, "Minors and students"): one place, so the decision_clip
    model and its singular test can't drift apart. Both are Postgres regular expressions, matched case-insensitively.
    "school" alone and "minor" are not youth words, on purpose ("school zone", "minor subdivision"), but a government or
    body named for a school is held out by the name pattern.
-#}

{% macro decision_clip_school_name_pattern() -%}
'school|board of education|\misd\M|\musd\M|unified|academy|student'
{%- endmacro %}

{% macro decision_clip_youth_pattern() -%}
'\m(students?|pupils?|youths?|juveniles?|child|children|childcare|kids?|teens?|teenagers?|scouts?|high school|middle school|elementary|kindergarten|preschool|day ?care|little league|boys (and|&) girls|4-h|graduat\w*)\M'
{%- endmacro %}
