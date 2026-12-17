{#- The document text the public view event_meeting_document serves (#557, #4140): the whole text when it mentions a
    data center (data_center_agenda_item reads those), else its first 800 characters. The pattern is wider than
    data_center_agenda_item's own (any spacing between the words), so every agenda it lists keeps its whole text.

    It reads only this row, so ensure_search_indexes can index the same expression. Looking up another table here
    made that impossible, and every search parsed all 479,623 documents. -#}
{%- macro meeting_document_served_content_sql() -%}
case when content ~* 'data[[:space:]-]*cent(er|re)|hyperscale|server farm' then content else left(content, 800) end
{%- endmacro %}
