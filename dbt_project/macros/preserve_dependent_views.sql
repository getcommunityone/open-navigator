{% macro capture_dependent_views_sql(target_schema, target_name) -%}
{#-
    Capture direct regular views (pg_class.relkind = 'v') depending on
    target_schema.target_name BEFORE dbt renames it to __dbt_backup (#940).

    Why before Rename #1:
      * Postgres binds views to the underlying relation's OID, not its name.
        Before the rename, pg_get_viewdef(oid, false) deparses that OID as
        target_schema.target_name; after the rename it would deparse as
        target_schema.target_name__dbt_backup.
      * Pre-locking the captured views outermost-first (highest dep_depth first)
        acquires AccessExclusiveLock in the same order concurrent readers take
        AccessShareLock (view -> base table), preventing AB-BA deadlocks during
        the swap. If swap_guard() set swap_guard.lock_timeout, lock_not_available
        propagates so the swap rolls back cleanly instead of queueing readers.

    The captured definitions live in pg_temp._dbt_swap_dependent_views for the
    duration of the swap and are replayed by rebind_dependent_views_sql() right
    after Rename #2 (__dbt_tmp -> target), before COMMIT and before
    DROP ... __dbt_backup CASCADE.
-#}
{%- set s_lit = target_schema | replace("'", "''") -%}
{%- set t_lit = target_name | replace("'", "''") -%}
create temp table if not exists _dbt_swap_dependent_views (
    target_schema text not null,
    target_name   text not null,
    view_schema   text not null,
    view_name     text not null,
    view_def      text not null,
    reloptions    text[],
    dep_depth     integer not null default 0
);
delete from pg_temp._dbt_swap_dependent_views
where target_schema = '{{ s_lit }}'
  and target_name   = '{{ t_lit }}';
do $preserve_views_capture$
declare
    v_target_oid oid;
    v_rec record;
    v_opts text;
begin
    select c.oid into v_target_oid
    from pg_catalog.pg_class c
    join pg_catalog.pg_namespace n on n.oid = c.relnamespace
    where n.nspname = '{{ s_lit }}'
      and c.relname = '{{ t_lit }}'
      and c.relkind in ('r', 'p', 'v');

    if v_target_oid is not null then
        insert into pg_temp._dbt_swap_dependent_views
            (target_schema, target_name, view_schema, view_name, view_def, reloptions, dep_depth)
        with recursive direct as (
            select distinct
                vc.oid as view_oid,
                vn.nspname as view_schema,
                vc.relname as view_name,
                vc.reloptions as reloptions
            from pg_catalog.pg_depend d
            join pg_catalog.pg_rewrite r on r.oid = d.objid
            join pg_catalog.pg_class vc on vc.oid = r.ev_class
            join pg_catalog.pg_namespace vn on vn.oid = vc.relnamespace
            where d.refclassid = 'pg_catalog.pg_class'::regclass
              and d.refobjid = v_target_oid
              and d.classid = 'pg_catalog.pg_rewrite'::regclass
              and d.deptype = 'n'
              and vc.oid <> v_target_oid
              and vc.relkind = 'v'
              and vn.nspname not in ('pg_catalog', 'information_schema')
              and vn.nspname not like 'pg\_temp\_%' escape '\'
        ),
        -- Walk all regular-view edges reachable from direct (including indirect diamonds
        -- V3 -> V2 -> V1 -> T where V3 also reads T directly) so dep_depth strictly orders
        -- outer views above every captured inner view they transitively depend on.
        walk as (
            select view_oid, 0 as depth from direct
            union all
            select vc.oid, w.depth + 1
            from walk w
            join pg_catalog.pg_depend d
              on d.refclassid = 'pg_catalog.pg_class'::regclass
             and d.refobjid = w.view_oid
             and d.classid = 'pg_catalog.pg_rewrite'::regclass
             and d.deptype = 'n'
            join pg_catalog.pg_rewrite r on r.oid = d.objid
            join pg_catalog.pg_class vc on vc.oid = r.ev_class
            where vc.relkind = 'v'
              and vc.oid <> w.view_oid
              and w.depth < 20
        ),
        depths as (
            select view_oid, max(depth) as dep_depth
            from walk
            where view_oid in (select view_oid from direct)
            group by view_oid
        )
        select
            '{{ s_lit }}',
            '{{ t_lit }}',
            d.view_schema,
            d.view_name,
            pg_catalog.pg_get_viewdef(d.view_oid, false),
            d.reloptions,
            coalesce(dp.dep_depth, 0)
        from direct d
        left join depths dp on dp.view_oid = d.view_oid;

        -- Pre-lock captured views outermost-first to match reader lock order (view -> table).
        for v_rec in
            select view_schema, view_name, view_def, reloptions
            from pg_temp._dbt_swap_dependent_views
            where target_schema = '{{ s_lit }}'
              and target_name   = '{{ t_lit }}'
            order by dep_depth desc, view_schema, view_name
        loop
            v_opts := case
                when v_rec.reloptions is not null and array_length(v_rec.reloptions, 1) > 0
                then ' with (' || array_to_string(v_rec.reloptions, ', ') || ')'
                else ''
            end;
            begin
                execute format(
                    'create or replace view %I.%I%s as %s',
                    v_rec.view_schema, v_rec.view_name, v_opts, v_rec.view_def
                );
            exception
                when lock_not_available or query_canceled or deadlock_detected then
                    raise;
                when others then
                    raise notice 'preserve_views: skipped pre-lock of %.% (%): %',
                        v_rec.view_schema, v_rec.view_name, sqlstate, sqlerrm;
            end;
        end loop;
    end if;
end
$preserve_views_capture$
{%- endmacro %}


{% macro rebind_dependent_views_sql(target_schema, target_name) -%}
{#-
    Rebind views captured by capture_dependent_views_sql() onto the newly swapped
    target_schema.target_name inside the same transaction, before COMMIT (#940).

    CREATE OR REPLACE VIEW keeps each view's OID intact (preserving grants, owner,
    comments, and any transitive views built over it) while moving its pg_depend
    edge from __dbt_backup to the new relation. When dbt later runs
    DROP TABLE/VIEW ... __dbt_backup CASCADE after COMMIT, none of the rebound
    views depend on __dbt_backup and none are dropped.

    If a breaking schema change (dropped/renamed/retyped column) prevents one view
    from rebinding, only that view fails inside its subtransaction and falls back
    to the CASCADE drop; compatible views still rebind.
-#}
{%- set s_lit = target_schema | replace("'", "''") -%}
{%- set t_lit = target_name | replace("'", "''") -%}
do $preserve_views_rebind$
declare
    v_rec record;
    v_opts text;
begin
    if to_regclass('pg_temp._dbt_swap_dependent_views') is not null then
        for v_rec in
            select view_schema, view_name, view_def, reloptions
            from pg_temp._dbt_swap_dependent_views
            where target_schema = '{{ s_lit }}'
              and target_name   = '{{ t_lit }}'
            order by dep_depth asc, view_schema, view_name
        loop
            v_opts := case
                when v_rec.reloptions is not null and array_length(v_rec.reloptions, 1) > 0
                then ' with (' || array_to_string(v_rec.reloptions, ', ') || ')'
                else ''
            end;
            begin
                execute format(
                    'create or replace view %I.%I%s as %s',
                    v_rec.view_schema, v_rec.view_name, v_opts, v_rec.view_def
                );
            exception
                when lock_not_available or query_canceled or deadlock_detected then
                    raise;
                when others then
                    raise notice 'preserve_views: could not rebind %.% (%): %',
                        v_rec.view_schema, v_rec.view_name, sqlstate, sqlerrm;
            end;
        end loop;

        delete from pg_temp._dbt_swap_dependent_views
        where target_schema = '{{ s_lit }}'
          and target_name   = '{{ t_lit }}';
    end if;
end
$preserve_views_rebind$
{%- endmacro %}
