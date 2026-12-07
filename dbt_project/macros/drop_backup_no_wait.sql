{% macro postgres__drop_relation(relation) -%}
{#-
    dbt's relation removal, except for a swap's leftover `<model>__dbt_backup` table (#2345).

    After a swap commits, dbt removes the backup with `drop table ... cascade`. Nobody reads the backup any more,
    but removing a table that has foreign keys also locks each FK parent. While another build holds that parent
    (a contract FK build holds SHARE ROW EXCLUSIVE on it for the whole build), the removal queues, and every later
    reader of the parent queues behind it. On 2026-12-07 that stalled the API's topic endpoints for 2½ hours.

    So a backup removal:
      * waits at most `backup_drop_lock_timeout` (default 5s) per attempt, so readers are never held longer;
      * on a busy lock, pauses 5s (queued readers go through) and retries, up to `backup_drop_max_attempts`
        (default 12, about 2 minutes);
      * if it still can't, renames the backup out of the way (`<name>__dbt_old_<n>`; a rename locks only that
        table, never the parents) so the next swap isn't blocked by the name, and leaves it for a later run;
      * first tries, once and without waiting, to remove earlier `__dbt_old_` leftovers of the same model.

    Every other removal is dbt's own (default__drop_relation).
-#}
{%- if relation.identifier is not none and relation.identifier.endswith('__dbt_backup') and relation.is_table -%}
  {%- set timeout = var('backup_drop_lock_timeout', '5s') -%}
  {%- set max_attempts = var('backup_drop_max_attempts', 12) -%}
  {%- set schema_lit = relation.schema | replace("'", "''") -%}
  {%- set ident_lit = relation.identifier | replace("'", "''") -%}
  {%- set old_prefix = (relation.identifier[:-12])[:40] ~ '__dbt_old_' -%}
  {% call statement('drop_relation', auto_begin=False) -%}
    do $drop_backup$
    declare
        attempts int := 0;
        r record;
        old_name text;
    begin
        -- Earlier leftovers of this model: one try each, no waiting.
        for r in
            select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
            where n.nspname = '{{ schema_lit }}' and c.relkind = 'r'
              and c.relname like '{{ old_prefix | replace("'", "''") | replace("_", "\\_") }}%'
        loop
            begin
                perform set_config('lock_timeout', '1s', true);
                execute format('drop table if exists %I.%I cascade', '{{ schema_lit }}', r.relname);
            exception when lock_not_available or deadlock_detected then
                raise notice 'drop_backup: % still busy; left for a later run', r.relname;
            end;
        end loop;

        loop
            begin
                perform set_config('lock_timeout', '{{ timeout }}', true);
                execute format('drop table if exists %I.%I cascade', '{{ schema_lit }}', '{{ ident_lit }}');
                exit;
            exception when lock_not_available or deadlock_detected then
                attempts := attempts + 1;
                if attempts >= {{ max_attempts }} then
                    old_name := left('{{ old_prefix | replace("'", "''") }}' || to_char(clock_timestamp(), 'YYYYMMDDHH24MISS'), 63);
                    perform set_config('lock_timeout', '{{ timeout }}', true);
                    execute format('alter table %I.%I rename to %I', '{{ schema_lit }}', '{{ ident_lit }}', old_name);
                    raise notice 'drop_backup: {{ ident_lit }} busy after % attempts; renamed to % for a later run',
                        attempts, old_name;
                    exit;
                end if;
                raise notice 'drop_backup: {{ ident_lit }} busy (an FK parent is locked); retry % of %',
                    attempts, {{ max_attempts }};
                perform pg_sleep(5);
            end;
        end loop;
    end
    $drop_backup$
  {%- endcall %}
{%- else -%}
  {{ default__drop_relation(relation) }}
{%- endif -%}
{%- endmacro %}
