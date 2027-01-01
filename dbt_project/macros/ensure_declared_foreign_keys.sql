{% macro ensure_declared_foreign_keys(dry_run=false) %}
{#-
    #783: put back every foreign key that a dbt model declares but Postgres lacks.

    dbt rebuilds a table and then drops the old relation with `drop ... cascade`
    (dbt/include/global_project/macros/relations/drop.sql). The CASCADE silently
    removes every child foreign key that pointed at the rebuilt parent, so keys
    declared in `schema.yml` vanish after a `dbt run`. Incremental models that are
    never dropped keep theirs, which is why the loss looks random.

    This reads `graph.nodes` (model-level `constraints:` and column-level
    `constraints:` of `type: foreign_key`) and adds each missing key with
    `ALTER TABLE ... ADD CONSTRAINT ... FOREIGN KEY ... REFERENCES ...`.

    It never deletes rows. A key is skipped, with a logged warning that names the
    table and the count, when:
      - the child or the parent relation does not exist yet;
      - the parent has no unique index or primary key on exactly `to_columns`
        (Postgres would reject the constraint);
      - the child has orphan rows (a non-null key with no matching parent row).
    A key that already exists on the same child columns and the same parent is left
    alone, whatever it is named.

    #3385: a key can be left pointing at a stale copy of its parent. When a parent's
    old table can't be dropped in time, `drop_backup_no_wait` renames it to
    `<parent>__dbt_old_<ts>`, and the child keys follow the rename. The key the macro
    would add then collides by name ("constraint ... already exists") and the hook
    fails. Before adding, the macro looks for such stale keys on the child: one with
    the name it would add (pointing anywhere else), or one on the same columns that
    points at a `<parent>__dbt_*` copy. It drops them and adds the key against the live
    parent in one `ALTER TABLE`, logged as "repointed". Only constraints are dropped,
    never rows or tables; the stale copies are left for the owner to remove.

    Runs from on-run-end after every `dbt run` and by hand:

        dbt run-operation ensure_declared_foreign_keys
        dbt run-operation ensure_declared_foreign_keys --args '{dry_run: true}'

    #6022: a column can instead declare a deferred key, which dbt does not put in the
    table it builds, so it can neither slow nor fail the build, and adds no edge to the
    DAG. Only this macro adds it, after the run:

        config:
          meta:
            deferred_foreign_key: {to: jurisdictions, to_column: jurisdiction_id}

    `to:` is read as `ref('model')` or `ref('package', 'model')`; any other form
    (a free-text `expression:`) is logged and skipped.
-#}
{%- if not execute -%}{{ return('') }}{%- endif -%}
{%- if target.type != 'postgres' -%}{{ return('') }}{%- endif -%}

{#- Collect (child node, columns, parent model name, parent columns) from the graph. -#}
{%- set specs = [] -%}
{%- for node in graph.nodes.values() if node.resource_type == 'model' and node.config.materialized in ('table', 'incremental') -%}
  {%- for c in node.constraints if c.type == 'foreign_key' -%}
    {%- do specs.append({'node': node, 'cols': c.columns or [], 'to': c.to, 'to_cols': c.to_columns or []}) -%}
  {%- endfor -%}
  {%- for col in node.columns.values() -%}
    {%- for c in col.constraints if c.type == 'foreign_key' -%}
      {%- do specs.append({'node': node, 'cols': [col.name], 'to': c.to, 'to_cols': c.to_columns or []}) -%}
    {%- endfor -%}
    {#- #6022: a key the build itself must not check; added here only. -#}
    {%- set later = ((col.config or {}).get('meta') or col.meta or {}).get('deferred_foreign_key') -%}
    {%- if later -%}
      {%- do specs.append({'node': node, 'cols': [col.name], 'to': "ref('" ~ later.to ~ "')", 'to_cols': [later.to_column]}) -%}
    {%- endif -%}
  {%- endfor -%}
{%- endfor -%}

{%- set added = [] -%}
{%- set repointed = [] -%}
{%- set present = [] -%}
{%- set skipped = [] -%}

{%- for s in specs -%}
  {%- set child = s.node -%}
  {%- set child_rel = child.schema ~ '.' ~ (child.alias or child.name) -%}
  {%- set label = child_rel ~ '(' ~ (s.cols | join(', ')) ~ ')' -%}

  {#- Resolve the parent relation. dbt hands the graph a `to:` already rendered to a
      relation ("db"."schema"."name"); a raw ref('name') is read too. -#}
  {%- set to_txt = (s.to or '') | trim -%}
  {%- set parent_schema = none -%}
  {%- set parent_name = none -%}
  {%- if to_txt.startswith('ref(') and to_txt.endswith(')') -%}
    {%- set ref_args = to_txt[4:-1].split(',') -%}
    {%- set parent_name = (ref_args[-1] | trim(" '\"")) -%}
    {%- set found = namespace(node=none) -%}
    {%- for n in graph.nodes.values() if n.resource_type in ('model', 'seed') and n.name == parent_name -%}
      {%- set found.node = n -%}
    {%- endfor -%}
    {%- if found.node is not none -%}
      {%- set parent_schema = found.node.schema -%}
      {%- set parent_name = found.node.alias or found.node.name -%}
    {%- else -%}
      {%- set parent_name = none -%}
    {%- endif -%}
  {%- elif to_txt -%}
    {%- set parts = to_txt.replace('"', '').split('.') -%}
    {%- if parts | length >= 2 -%}
      {%- set parent_schema = parts[-2] | trim -%}
      {%- set parent_name = parts[-1] | trim -%}
    {%- endif -%}
  {%- endif -%}

  {%- if parent_name is none or parent_schema is none or not s.cols or not s.to_cols or (s.cols | length) != (s.to_cols | length) -%}
    {%- do skipped.append(label ~ ': cannot resolve parent or columns from "' ~ (s.to or '') ~ '"') -%}
  {%- else -%}
    {%- set parent_rel = parent_schema ~ '.' ~ parent_name -%}
    {%- set both = run_query("select to_regclass('" ~ child_rel ~ "') is not null and to_regclass('" ~ parent_rel ~ "') is not null") -%}
    {%- if not (both and both.rows and both.rows[0][0]) -%}
      {%- do skipped.append(label ~ ': child or parent table not built yet') -%}
    {%- else -%}
      {%- set cols_arr = "array['" ~ (s.cols | join("','")) ~ "']::name[]" -%}
      {%- set pcols_arr = "array['" ~ (s.to_cols | join("','")) ~ "']::name[]" -%}

      {#- Already there under any name? Same child columns, same parent. -#}
      {%- set exists_sql -%}
        select 1
        from pg_constraint c
        where c.contype = 'f'
          and c.conrelid = '{{ child_rel }}'::regclass
          and c.confrelid = '{{ parent_rel }}'::regclass
          and (select array_agg(a.attname order by k.ord)
               from unnest(c.conkey) with ordinality k(attnum, ord)
               join pg_attribute a on a.attrelid = c.conrelid and a.attnum = k.attnum
              ) = {{ cols_arr }}
        limit 1
      {%- endset -%}
      {%- set have = run_query(exists_sql) -%}
      {%- if have and have.rows | length > 0 -%}
        {%- do present.append(label) -%}
      {%- else -%}
        {#- Postgres needs a unique non-partial index (or PK) on the parent columns. -#}
        {%- set uniq_sql -%}
          select 1
          from pg_index ix
          where ix.indrelid = '{{ parent_rel }}'::regclass
            and ix.indisunique
            and ix.indpred is null
            and (select array_agg(a.attname order by k.ord)
                 from unnest(ix.indkey) with ordinality k(attnum, ord)
                 join pg_attribute a on a.attrelid = ix.indrelid and a.attnum = k.attnum
                ) = {{ pcols_arr }}
          limit 1
        {%- endset -%}
        {%- set has_unique = run_query(uniq_sql) -%}
        {%- if not (has_unique and has_unique.rows | length > 0) -%}
          {%- do skipped.append(label ~ ': ' ~ parent_rel ~ ' has no unique key on (' ~ (s.to_cols | join(', ')) ~ ')') -%}
        {%- else -%}
          {#- Orphans: a fully non-null child key with no parent row. Never delete them. -#}
          {%- set orphan_sql -%}
            select count(*)
            from {{ child_rel }} c
            where {% for col in s.cols %}c.{{ adapter.quote(col) }} is not null{% if not loop.last %} and {% endif %}{% endfor %}
              and not exists (
                select 1 from {{ parent_rel }} p
                where {% for col in s.cols %}p.{{ adapter.quote(s.to_cols[loop.index0]) }} = c.{{ adapter.quote(col) }}{% if not loop.last %} and {% endif %}{% endfor %}
              )
          {%- endset -%}
          {%- set orphans = run_query(orphan_sql) -%}
          {%- set n_orphans = orphans.rows[0][0] | int -%}
          {%- if n_orphans > 0 -%}
            {%- do skipped.append(label ~ ' -> ' ~ parent_rel ~ ': ' ~ n_orphans ~ ' orphan row(s); not added') -%}
          {%- else -%}
            {%- set cname = ((child.alias or child.name) ~ '_' ~ (s.cols | join('_')) ~ '_fkey')[:63] -%}
            {#- #3385: stale keys on the child. The name we would add, pointing anywhere else (so the add
                would fail on the name), or a key on the same columns that points at a `<parent>__dbt_*`
                copy (an old table renamed out of the way by drop_backup_no_wait). -#}
            {%- set stale_prefix = (parent_name[:40] | replace('_', '\\_')) ~ '\\_\\_dbt\\_%' -%}
            {%- set stale_sql -%}
              select s.conname
              from pg_constraint s
              join pg_class pc on pc.oid = s.confrelid
              where s.contype = 'f'
                and s.conrelid = '{{ child_rel }}'::regclass
                and (
                  s.conname = '{{ cname }}'
                  or (
                    pc.relnamespace = (select relnamespace from pg_class where oid = '{{ parent_rel }}'::regclass)
                    and pc.relname like '{{ stale_prefix }}'
                    and (select array_agg(a.attname order by k.ord)
                         from unnest(s.conkey) with ordinality k(attnum, ord)
                         join pg_attribute a on a.attrelid = s.conrelid and a.attnum = k.attnum
                        ) = {{ cols_arr }}
                  )
                )
              order by s.conname
            {%- endset -%}
            {%- set stale = run_query(stale_sql) -%}
            {%- set stale_names = [] -%}
            {%- if stale and stale.rows -%}
              {%- for r in stale.rows -%}{%- do stale_names.append(r[0]) -%}{%- endfor -%}
            {%- endif -%}
            {%- if not dry_run -%}
              {#- One statement, so the child is never left without its key. -#}
              {%- set drops = [] -%}
              {%- for n in stale_names -%}
                {%- do drops.append(' drop constraint if exists ' ~ adapter.quote(n) ~ ',') -%}
              {%- endfor -%}
              {%- do run_query(
                  'alter table ' ~ child_rel ~ (drops | join('')) ~ ' add constraint ' ~ adapter.quote(cname)
                  ~ ' foreign key (' ~ (s.cols | join(', '))
                  ~ ') references ' ~ parent_rel ~ ' (' ~ (s.to_cols | join(', ')) ~ ')'
              ) -%}
            {%- endif -%}
            {%- if stale_names -%}
              {%- do repointed.append(label ~ ' -> ' ~ parent_rel ~ ' (was ' ~ (stale_names | join(', ')) ~ ')') -%}
            {%- else -%}
              {%- do added.append(label ~ ' -> ' ~ parent_rel) -%}
            {%- endif -%}
          {%- endif -%}
        {%- endif -%}
      {%- endif -%}
    {%- endif -%}
  {%- endif -%}
{%- endfor -%}

{{ log('ensure_declared_foreign_keys' ~ (' (dry run)' if dry_run else '') ~ ': ' ~ (added | length) ~ ' added, ' ~ (repointed | length) ~ ' repointed, ' ~ (present | length) ~ ' already present, ' ~ (skipped | length) ~ ' skipped', info=true) }}
{%- for a in added %}{{ log('  + ' ~ a, info=true) }}{%- endfor %}
{%- for a in repointed %}{{ log('  ~ repointed ' ~ a, info=true) }}{%- endfor %}
{%- for k in skipped %}{{ log('  ! skipped ' ~ k, info=true) }}{%- endfor %}
{%- do return('') -%}
{% endmacro %}
