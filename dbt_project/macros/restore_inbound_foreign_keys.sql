{% macro restore_inbound_foreign_keys(parent, parent_column, children) %}
{#-
    Put back the foreign keys other tables hold on `parent` after a table swap removed them (#4589).

    A table build swaps the new table in and removes the old one with `drop ... cascade` (postgres__drop_relation),
    which also removes every foreign key that pointed at the old table. A child that is rebuilt after the parent gets
    its key back from its own contract; a child that isn't rebuilt that night (a model tagged protected_after_drop)
    keeps no key until this runs. Run it as a post-hook outside the transaction, so it runs after that removal.

    `children` is a list of [table, column] in the parent's schema. For each child that exists and has no foreign key
    from `column` to the live parent, it adds `<table>_<column>_fkey` NOT VALID (no full scan, no long lock), then
    validates it. A key that still points at a renamed leftover of the parent (`<parent>__dbt_old_<n>`, when the old
    table was too busy to remove) is replaced. A busy lock or a row with no parent leaves a notice, not a failed
    build: the nightly row-count guard is what stops a bad rebuild.
-#}
{%- set schema_lit = parent.schema | replace("'", "''") -%}
{%- set parent_lit = parent.identifier | replace("'", "''") -%}
do $restore_fk$
declare
    child_table text;
    child_column text;
    fk_name text;
    old_fk text;
begin
    {%- for child in children %}
    child_table := '{{ child[0] | replace("'", "''") }}';
    child_column := '{{ child[1] | replace("'", "''") }}';
    fk_name := left(child_table || '_' || child_column || '_fkey', 63);
    if to_regclass(format('%I.%I', '{{ schema_lit }}', child_table)) is not null
       and not exists (
           select 1 from pg_constraint c
           where c.contype = 'f'
             and c.conrelid = format('%I.%I', '{{ schema_lit }}', child_table)::regclass
             and c.confrelid = format('%I.%I', '{{ schema_lit }}', '{{ parent_lit }}')::regclass
       ) then
        begin
            perform set_config('lock_timeout', '10s', true);
            -- A key with this name that points elsewhere points at a leftover of the parent: replace it.
            select c.conname into old_fk from pg_constraint c
            where c.contype = 'f' and c.conname = fk_name
              and c.conrelid = format('%I.%I', '{{ schema_lit }}', child_table)::regclass;
            if old_fk is not null then
                execute format('alter table %I.%I drop constraint %I', '{{ schema_lit }}', child_table, old_fk);
            end if;
            execute format(
                'alter table %I.%I add constraint %I foreign key (%I) references %I.%I (%I) not valid',
                '{{ schema_lit }}', child_table, fk_name, child_column,
                '{{ schema_lit }}', '{{ parent_lit }}', '{{ parent_column | replace("'", "''") }}'
            );
            begin
                execute format('alter table %I.%I validate constraint %I', '{{ schema_lit }}', child_table, fk_name);
                raise notice 'restore_inbound_foreign_keys: % restored on %.%', fk_name, '{{ schema_lit }}', child_table;
            exception when foreign_key_violation then
                raise notice 'restore_inbound_foreign_keys: %.% has rows with no parent; % kept NOT VALID',
                    '{{ schema_lit }}', child_table, fk_name;
            end;
        exception when lock_not_available or deadlock_detected then
            raise notice 'restore_inbound_foreign_keys: %.% busy; % not restored this run',
                '{{ schema_lit }}', child_table, fk_name;
        end;
    end if;
    {%- endfor %}
end
$restore_fk$
{% endmacro %}
