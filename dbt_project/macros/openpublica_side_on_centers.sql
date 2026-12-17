{% macro openpublica_side_on_centers(item_side, read_alias) %}
{#-
    The side an Open Publica comment counts for on data centers (#4040).

    read_alias is a left join to int_openpublica_comment__data_center_side. A comment read against the data-centers
    questions counts its side on data centers (for or against); read with no side, it keeps only a question or
    concerns-only reading of the item, never the item's for or against. A comment not read yet keeps the item's side.
-#}
(
    case
        when {{ read_alias }}.openpublica_meeting_comment_id is null then {{ item_side }}
        when {{ read_alias }}.side_on_centers is not null then {{ read_alias }}.side_on_centers
        when {{ item_side }} in ('asked_question', 'concerns_only') then {{ item_side }}
    end
)
{% endmacro %}
