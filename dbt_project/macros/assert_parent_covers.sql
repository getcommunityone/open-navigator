{#-
  assert_parent_covers (#2693): fail a model in milliseconds, before its heavy query, when a table it has a foreign key
  to is missing keys that a seed already has. That happens when a seed gains rows (new curated topics) and a child model
  is rebuilt on its own: the parent is stale, and the FK would only fail at the end of the child's insert (71 minutes
  for topic_legislation_bill on 2026-12-08).

  parent / parent_key: the FK target and its key column. source / source_key: the seed whose keys the parent must cover.
  fix: the command that rebuilds the parent, shown in the error.
-#}
{% macro assert_parent_covers(parent, parent_key, source, source_key, fix) -%}
do $guard$
declare
    missing text;
begin
    select string_agg(s.k, ', ' order by s.k) into missing
    from (
        select distinct {{ source_key }}::text as k
        from {{ source }}
        where {{ source_key }} is not null
    ) s
    where not exists (select 1 from {{ parent }} p where p.{{ parent_key }}::text = s.k);
    if missing is not null then
        raise exception '% is stale: no rows for % % from %. Rebuild it first: %',
            '{{ parent }}', '{{ parent_key }}', left(missing, 200), '{{ source }}', '{{ fix }}';
    end if;
end
$guard$
{%- endmacro %}
