{#-
    How int_decision_spoken_start (#5989) compares a decision's words with what a recording says.
    spoken_words: the words of a text, lower case, split on anything that is not a letter or a digit.
    spoken_word_stem: "licenses" and "license" are one word; a short word keeps its s ("gas", "bus").
-#}

{% macro spoken_words(expr) -%}
string_to_array(btrim(regexp_replace(lower(coalesce({{ expr }}, '')), '[^a-z0-9]+', ' ', 'g')), ' ')
{%- endmacro %}

{% macro spoken_word_stem(expr) -%}
case when length({{ expr }}) > 4 and {{ expr }} like '%s' then left({{ expr }}, -1) else {{ expr }} end
{%- endmacro %}

{#- Words any item may have: they say nothing about which item this is. -#}
{% macro decision_start_common_words() -%}
array[
    'the','a','an','of','to','and','for','in','on','at','by','with','from','as','is','are','was','were','be','been','this',
    'that','these','those','it','its','or','not','no','into','over','under','per','via','new','city','county','town','council',
    'board','commission','committee','meeting','approve','approved','approval','approves','vote','voted','votes','motion',
    'item','resolution','ordinance','request','requests','requested','public','hearing','favorable','recommendation',
    'unanimously','license','application','regarding','amend','amendment','authorize','authorizing','year','years','adopt',
    'adopted','adoption','deny','denied','denial','would','will','all','any','which','their','passed','passes','pass',
    'member','members','staff','project','plan','agreement','contract'
]::text[]
{%- endmacro %}

{#- The words a chair or clerk uses to call an item. -#}
{% macro item_called_pattern() -%}
'\m(item (number|no|[a-z0-9]\M)|next (item|one|is|up)|agenda item|application (of|for|from)\M|case (number|no)\M|resolution (number|no|[0-9])|ordinance (number|no|[0-9])|an ordinance|a resolution|bill (number|no)|public hearing|continue with|move on to|moving on|docket|petition)'
{%- endmacro %}

{#- Words that end one item or open the next. -#}
{% macro item_over_pattern() -%}
'\m(item (number|no|[a-z0-9])|next (item|one|case)|agenda item|case (number|no)|motion (carries|passes|approved)|all (those )?in favor|hereby concurs)\M'
{%- endmacro %}
