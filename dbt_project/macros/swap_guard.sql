{% macro swap_guard(lock_timeout='10s') -%}
{#-
    In-transaction pre-hook that keeps a `table` rebuild from blocking readers or overlapping itself
    (#935, #938). Pair it with swap_guard_check() as the FIRST in-transaction post_hook.

    dbt's table materialization runs, in ONE transaction: the in-transaction pre_hooks, the build of
    <model>__dbt_tmp and its `indexes`, the rename of the live table to __dbt_backup, the rename of
    the tmp table in, the in-transaction post_hooks, and COMMIT. The renames take ACCESS EXCLUSIVE
    locks. Two things made that hurt:

      * The renames queue behind any running reader, and every new reader queues behind them, with
        no limit. A lock_timeout on the RENAMES caps that wait: if the swap can't get its lock in
        time, the transaction rolls back (the old table keeps serving) instead of freezing readers.
      * Two builds of the same model overlapping doubled the IO and the lock chains.
        pg_try_advisory_xact_lock lets only one build per relation hold the transaction; a second
        one raises at once.

    The timeout is NOT set here. A model with contract foreign keys creates its tmp table with
    `references <parent>`, which takes SHARE ROW EXCLUSIVE on the parent and waits for sibling models
    building against the same parent; a timeout over the whole build would fail them for no reason.
    This hook only records the timeout (transaction-local setting swap_guard.lock_timeout); the
    project's postgres__rename_relation applies it immediately before each rename, and only in a
    transaction this hook started.

    NEVER give such a model a before-begin hook ({'sql': ..., 'transaction': false} in pre_hook).
    dbt runs a literal `commit;` before those, after which psycopg2 never opens a transaction
    again: every later statement autocommits, the renames stop being atomic (a reader between them
    gets "relation does not exist"), and transaction-local settings / xact locks end with their own
    statement. swap_guard_check() catches that. Statements that lock OTHER tables (adding a foreign
    key) belong in after-commit post_hooks ({'sql': ..., 'transaction': false} in post_hook), so they
    never wait while holding the swapped table's lock.
    See web_docs/docs/development/non-blocking-table-rebuilds.md.

        pre_hook=["{{ swap_guard() }}"],
        post_hook=["{{ swap_guard_check() }}"]
-#}
select set_config('swap_guard.txid', txid_current()::text, true),
       set_config('swap_guard.lock_timeout', '{{ lock_timeout }}', true);
do $swap_guard$
begin
    if not pg_try_advisory_xact_lock(hashtext('{{ this }}')) then
        raise exception 'swap_guard: another build of {{ this }} is running; not starting a second one';
    end if;
end
$swap_guard$
{%- endmacro %}


{% macro swap_guard_check() -%}
{#-
    In-transaction post_hook for swap_guard(), and it must be the FIRST post_hook: it runs right after
    the renames, before COMMIT.

      * It fails the build if the swap did not run in the transaction swap_guard() started (the txid
        it recorded with a transaction-local setting is gone or different), which means the renames
        were not atomic.
      * It ends the rename timeout (lock_timeout back to default, swap_guard.lock_timeout cleared), so
        nothing after the renames inherits it.
-#}
do $swap_guard_check$
begin
    if coalesce(current_setting('swap_guard.txid', true), '') <> txid_current()::text then
        raise exception 'swap_guard_check: {{ this }} was swapped outside the guarded transaction (a before-begin hook?); the renames were not atomic';
    end if;
end
$swap_guard_check$;
set local lock_timeout to default;
select set_config('swap_guard.lock_timeout', '', true)
{%- endmacro %}


{% macro postgres__rename_relation(from_relation, to_relation) -%}
{#-
    dbt's rename, plus two safeguards:
      1. swap_guard's lock_timeout (#938): when the current transaction was started by
         swap_guard() (it recorded swap_guard.lock_timeout), the rename (and any view
         pre-lock) waits at most that long for its lock and otherwise fails, rolling the
         swap back. Outside a guarded transaction the setting is empty.
      2. In-transaction dependent-view preservation (#940): on a dbt swap
         (target -> target__dbt_backup, then target__dbt_tmp -> target), capture direct
         dependent regular views before Rename #1 and rebind them onto the new relation
         immediately after Rename #2, before COMMIT. Because CREATE OR REPLACE VIEW
         updates pg_depend in place without changing the view's OID, neither public
         serving views nor unselected dbt view models are dropped when dbt later runs
         DROP ... __dbt_backup CASCADE, and readers never see a "does not exist" window.
-#}
  {% set target_name = adapter.quote_as_configured(to_relation.identifier, 'identifier') %}
  {#- Match dbt-postgres's postgres__make_relation_with_suffix truncation (63-byte NAMEDATALEN):
      a model > 51 chars gets identifier[:max_len - 12] ~ '__dbt_backup', and > 54 chars gets
      identifier[:max_len - 9] ~ '__dbt_tmp'. -#}
  {% set max_len = from_relation.relation_max_name_length() %}
  {% set is_backup_rename = (
      from_relation.schema is not none
      and from_relation.identifier is not none
      and to_relation.identifier == (from_relation.identifier[:max_len - 12] ~ '__dbt_backup')
  ) %}
  {% set is_swap_in_rename = (
      to_relation.schema is not none
      and to_relation.identifier is not none
      and from_relation.identifier == (to_relation.identifier[:max_len - 9] ~ '__dbt_tmp')
  ) %}
  {% set max_attempts = var('swap_guard_max_attempts', 120) %}
  {% set rename_sql = "'alter table " ~ (from_relation.render() | replace("'", "''")) ~ " rename to " ~ (target_name | replace("'", "''")) ~ "'" %}
  {% set relation_literal = "'" ~ (from_relation.render() | replace("'", "''")) ~ "'" %}
  {% call statement('rename_relation') -%}
    {%- if is_backup_rename %}
    {{ capture_dependent_views_sql(from_relation.schema, from_relation.identifier) }};
    {%- endif %}
    {#- #2345: in a guarded transaction, a swap that can't get its locks (the dependent views', then the table's)
        within swap_guard's lock_timeout no longer rolls the finished build back. It retries: each attempt holds readers for at most the timeout, the pause
        between attempts lets queued readers through, and it gives up only after max_attempts (about 30 minutes at
        the defaults). A failed attempt is a rolled-back subtransaction, so it holds no lock while it waits. Outside
        a guarded transaction (no swap_guard.lock_timeout) it renames once, as dbt does. -#}
    do $swap_rename$
    declare
        lt text := coalesce(current_setting('swap_guard.lock_timeout', true), '');
        attempts int := 0;
        v record;
    begin
        loop
            begin
                if lt <> '' then
                    perform set_config('lock_timeout', lt, true);
                end if;
                {%- if is_backup_rename %}
                -- Pre-lock the captured dependent views outermost-first (reader lock order, view -> table), by
                -- replacing each with its own definition (AccessExclusiveLock on the view only).
                for v in
                    select view_schema, view_name, view_def, reloptions
                    from pg_temp._dbt_swap_dependent_views
                    where target_schema = {{ "'" ~ (from_relation.schema | replace("'", "''")) ~ "'" }}
                      and target_name   = {{ "'" ~ (from_relation.identifier | replace("'", "''")) ~ "'" }}
                    order by dep_depth desc, view_schema, view_name
                loop
                    begin
                        execute format(
                            'create or replace view %I.%I%s as %s', v.view_schema, v.view_name,
                            case when v.reloptions is not null and array_length(v.reloptions, 1) > 0
                                 then ' with (' || array_to_string(v.reloptions, ', ') || ')' else '' end,
                            v.view_def);
                    exception
                        when lock_not_available or query_canceled or deadlock_detected then raise;
                        when others then
                            raise notice 'preserve_views: skipped pre-lock of %.% (%): %',
                                v.view_schema, v.view_name, sqlstate, sqlerrm;
                    end;
                end loop;
                {%- endif %}
                execute {{ rename_sql }};
                exit;
            exception when lock_not_available or deadlock_detected then
                attempts := attempts + 1;
                if lt = '' or attempts >= {{ max_attempts }} then
                    raise;
                end if;
                raise notice 'swap_guard: % is busy (readers); rename retry % of %', {{ relation_literal }}, attempts, {{ max_attempts }};
                perform pg_sleep(5);
            end;
        end loop;
    end
    $swap_rename$
    {%- if is_swap_in_rename %};
    {{ rebind_dependent_views_sql(to_relation.schema, to_relation.identifier) }}
    {%- endif %}
  {%- endcall %}
{% endmacro %}
