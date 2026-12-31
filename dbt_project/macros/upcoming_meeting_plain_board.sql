{# A board's name without the words that only say which meeting it is: "regular city council", "city council special" and
   "city council meeting 3rd tuesday" are all "city council" (#5889). Takes a key made by upcoming_meeting_body_key.
   A work session, a workshop or a committee keeps its own name. Null when nothing is left. #}
{% macro upcoming_meeting_plain_board(key) -%}
nullif(trim(regexp_replace(regexp_replace(
    {{ key }},
    '\m(regular|special|called|meetings?|agendas?|1st|2nd|3rd|4th|5th|first|second|third|fourth|(mon|tues|wednes|thurs|fri|satur|sun)day)\M', ' ', 'g'),
    ' +', ' ', 'g')), '')
{%- endmacro %}

{# Files that hold another board's agenda (#5889): a town posts one packet under each committee's own file, and the items are
   then those of the first committee in it. Two files of a place and day with the same items, under boards whose names don't
   hold each other, are such copies. A joint meeting is one agenda for both, and a file for all the "committees" is the
   packet itself. `rows` has jurisdiction_id, meeting_date, title, body_name and agenda_url. #}
{% macro upcoming_meeting_shared_files(rows) -%}
    select distinct a.jurisdiction_id, a.agenda_url
    from {{ rows }}_named as a
    join {{ rows }}_named as b
        on b.jurisdiction_id = a.jurisdiction_id
       and b.meeting_date = a.meeting_date
       and b.items = a.items
       and b.agenda_url <> a.agenda_url
       and position(a.board in b.board) = 0
       and position(b.board in a.board) = 0
    where a.board !~ '\mcommittees\M'
{%- endmacro %}

{# The files `upcoming_meeting_shared_files` compares: those with items whose name says a board, without the words around it. #}
{% macro upcoming_meeting_named_files(rows) -%}
    select f.jurisdiction_id, f.meeting_date, f.agenda_url, f.items, f.board
    from (
        select
            p.jurisdiction_id,
            p.meeting_date,
            p.agenda_url,
            i.items,
            trim(regexp_replace(regexp_replace(
                {{ upcoming_meeting_plain_board(upcoming_meeting_body_key('coalesce(p.title, p.body_name)')) }},
                '\m(packet|materials|notices?|of public hearing|public hearing|pdf|draft|final|revised|amended|view the|work ?session|workshop|january|february|march|april|may|june|july|august|september|october|november|december|[0-9]+)\M', ' ', 'g'),
                ' +', ' ', 'g')) as board
        from {{ rows }} as p
        inner join {{ source('bronze', 'bronze_meeting_agenda_item') }} as i
            on i.jurisdiction_id = p.jurisdiction_id
           and i.url_sha256 = encode(sha256(convert_to(p.agenda_url, 'UTF8')), 'hex')
        where p.agenda_url is not null
          and i.items <> '{}'
    ) as f
    where f.board ~ '\m(board|commission|committees?|council|court|authority|trustees|supervisors|aldermen)\M'
      and f.board !~ '\mjoint\M'
{%- endmacro %}
