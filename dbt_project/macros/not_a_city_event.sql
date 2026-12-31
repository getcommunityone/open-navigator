{#
    Titles on a government's calendar that are notices, not something to go to (#5780): trash, leaf and Christmas tree
    collection, closed offices and the holiday itself. "Holiday Artisan Market" and "Holiday tree lighting" are events.
    POSIX regex, used with ~*.
#}
{% macro not_a_city_event_regex() -%}
\m(trash|garbage|refuse|recycl\w*|bulk|bulky|leaf|leaves|yard waste|brush|tree|metal goods|solid waste)\M.*\m(pick\W{0,3}ups?|collect\w*)\M|\m(pick\W{0,3}up|collection|collected)\M.*\m(trash|garbage|recycl\w*|tree)\M|\mno (trash|garbage|recycl\w*)\M|\m(christmas|thanksgiving) holiday( *\W.*| observed.*| office.*| closures?.*| service.*)?$|^holiday( *[-:(].*)?$|\moffices? (will be )?clos\w+
{%- endmacro %}
