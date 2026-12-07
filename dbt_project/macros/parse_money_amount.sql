{#-
  parse_money_amount(expr) -> numeric dollar amount, or NULL when `expr` is not a
  single clean money figure (#2091).

  The AI writes financial_items[].amount as a JSON number or as text. Text comes
  in several number formats, and the decimal point must survive all of them:

    '258559.25' / 258559.25    -> 258559.25   (plain number)
    '$258,559.25'              -> 258559.25   (comma thousands, point decimal)
    '258,559,25' / '732,19'    -> 258559.25 / 732.19
                                  (decimal comma: a last group of 1-2 digits after
                                   a comma cannot be a thousands group)
    '258.559,25'               -> 258559.25   (point thousands, comma decimal)
    '1.279.840'                -> 1279840     (point thousands, two or more groups)
    '1.2 to 1.3 million', 'TBD' -> NULL       (free text; raw text stays in notes)

  The old cast stripped every comma and then cast, so a decimal comma merged the
  cents into the dollars: '258,559,25' became 25,855,925 (100x too large).

  Whitespace and '$' are dropped first. A lone '1.234' stays 1.234 (point decimal):
  one point-separated group is ambiguous and the prompt asks for US formatting.
  Guarded by tests/assert_parse_money_amount_known_answers.sql.
-#}
{% macro parse_money_amount(expr) -%}
{%- set s -%}regexp_replace(({{ expr }})::text, '[\s$]', '', 'g'){%- endset -%}
(
    case
        -- plain digits, or comma thousands; optional point decimal
        when {{ s }} ~ '^-?([0-9]+|[0-9]{1,3}(,[0-9]{3})+)(\.[0-9]+)?$'
            then replace({{ s }}, ',', '')::numeric
        -- decimal comma, optionally with comma thousands ('258,559,25', '732,19')
        when {{ s }} ~ '^-?([0-9]+|[0-9]{1,3}(,[0-9]{3})+),[0-9]{1,2}$'
            then replace(regexp_replace({{ s }}, ',([0-9]{1,2})$', '.\1'), ',', '')::numeric
        -- point thousands with a decimal comma ('258.559,25')
        when {{ s }} ~ '^-?[0-9]{1,3}(\.[0-9]{3})+,[0-9]{1,2}$'
            then replace(replace({{ s }}, '.', ''), ',', '.')::numeric
        -- point thousands, two or more groups, no decimals ('1.279.840')
        when {{ s }} ~ '^-?[0-9]{1,3}(\.[0-9]{3}){2,}$'
            then replace({{ s }}, '.', '')::numeric
    end
)
{%- endmacro %}
