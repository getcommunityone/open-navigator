{#
  Copy dbt model and column descriptions into the database as COMMENT ON TABLE / COMMENT ON COLUMN (#4205).

  Why a run-operation and not persist_docs: turning on `persist_docs` changes a config in dbt_project.yml, so the
  nightly `state:modified+` run would rebuild every model (a multi-hour run). This macro is called by no model, so
  adding or changing it marks nothing as modified. It only writes comments; it changes no data and no relation.

  For every enabled model in the project it finds the relation in the target by schema and alias. The served
  `public.<name>` views and tables are copies of `gold.<name>` (publish_public_serving), so a gold model's
  descriptions also go on `public.<same name>` when that exists (and no public model has the name):
    - a relation that doesn't exist (ephemeral, not built yet) is skipped;
    - a documented column the relation doesn't have is skipped;
    - an empty description is skipped (an existing comment is left as it is).
  It prints how many table and column comments it set and how many it skipped.

  Usage (after the nightly dbt step):
    dbt run-operation apply_column_comments                            # write the comments
    dbt run-operation apply_column_comments --args '{dry_run: true}'   # print the statements, write nothing

  The publish to Neon / Lakebase copies tables with a drop-and-rename swap, which loses comments; it re-applies them
  from target/manifest.json itself (hosting.neon.sync_public_to_neon).
#}
{% macro apply_column_comments(dry_run=false) %}
    {%- if not execute -%}{{ return(none) }}{%- endif -%}
    {#- --args '{dry_run: "true"}' arrives as a string: only a real yes means a dry run. -#}
    {%- set dry_run = dry_run in [true, 'true', 'True', 'yes', 1] -%}
    {%- if target.type != 'postgres' -%}
        {{ log("apply_column_comments: target type " ~ target.type ~ " is not postgres; nothing done", info=true) }}
        {{ return(none) }}
    {%- endif -%}

    {#- The models to document, and the schemas they live in. -#}
    {%- set models = [] -%}
    {%- set schemas = ['public'] -%}
    {%- set public_aliases = [] -%}
    {%- for node in graph.nodes.values() -%}
        {%- if node.resource_type == 'model' and node.config.materialized != 'ephemeral' -%}
            {%- do models.append(node) -%}
            {%- if node.schema not in schemas -%}{%- do schemas.append(node.schema) -%}{%- endif -%}
            {%- if node.schema == 'public' -%}{%- do public_aliases.append(node.alias or node.name) -%}{%- endif -%}
        {%- endif -%}
    {%- endfor -%}
    {%- if not models -%}
        {{ log("apply_column_comments: no models", info=true) }}
        {{ return(none) }}
    {%- endif -%}

    {#- One catalog read: every relation in those schemas, its kind and its columns. -#}
    {%- set schema_list = [] -%}
    {%- for s in schemas -%}{%- do schema_list.append(apply_column_comments_literal(s)) -%}{%- endfor -%}
    {%- set catalog_sql -%}
        select n.nspname, c.relname, c.relkind, a.attname
        from pg_catalog.pg_class c
        join pg_catalog.pg_namespace n on n.oid = c.relnamespace
        left join pg_catalog.pg_attribute a
          on a.attrelid = c.oid and a.attnum > 0 and not a.attisdropped
        where n.nspname in ({{ schema_list | join(', ') }})
          and c.relkind in ('r', 'p', 'v', 'm', 'f')
    {%- endset -%}
    {%- set relations = {} -%}
    {%- for row in run_query(catalog_sql).rows -%}
        {%- set key = row[0] ~ '.' ~ row[1] -%}
        {%- if key not in relations -%}
            {%- do relations.update({key: {'kind': row[2], 'columns': []}}) -%}
        {%- endif -%}
        {%- if row[3] is not none -%}{%- do relations[key]['columns'].append(row[3]) -%}{%- endif -%}
    {%- endfor -%}

    {%- set counts = {'tables': 0, 'columns': 0, 'missing_relations': 0, 'missing_columns': 0, 'undocumented': 0} -%}
    {#- [schema, identifier, node, is_public_mirror] for each relation to document. -#}
    {%- set targets = [] -%}
    {%- for node in models | sort(attribute='unique_id') -%}
        {%- set identifier = node.alias or node.name -%}
        {%- do targets.append([node.schema, identifier, node, false]) -%}
        {%- if node.schema == 'gold' and identifier not in public_aliases -%}
            {%- do targets.append(['public', identifier, node, true]) -%}
        {%- endif -%}
    {%- endfor -%}

    {%- for t in targets -%}
        {%- set schema, identifier, node = t[0], t[1], t[2] -%}
        {%- set rel = relations.get(schema ~ '.' ~ identifier) -%}
        {%- if rel is none -%}
            {#- Most gold models are not served, so a missing public mirror is not counted. -#}
            {%- if not t[3] -%}{%- do counts.update({'missing_relations': counts['missing_relations'] + 1}) -%}{%- endif -%}
        {%- else -%}
            {%- set table_description = (node.description or '') | trim -%}
            {%- set columns = [] -%}
            {%- for col in node.columns.values() -%}
                {%- set description = (col.description or '') | trim -%}
                {%- if not description -%}
                    {%- if not t[3] -%}{%- do counts.update({'undocumented': counts['undocumented'] + 1}) -%}{%- endif -%}
                {%- elif col.name in rel['columns'] -%}
                    {%- do columns.append([col.name, description]) -%}
                {%- elif (col.name | lower) in rel['columns'] -%}
                    {%- do columns.append([col.name | lower, description]) -%}
                {%- elif not t[3] -%}
                    {#- Skips count once per model, not again for its public mirror (a served projection may drop columns). -#}
                    {%- do counts.update({'missing_columns': counts['missing_columns'] + 1}) -%}
                {%- endif -%}
            {%- endfor -%}
            {%- set statements = apply_column_comments_sql(schema, identifier, rel['kind'], table_description, columns) | trim -%}
            {%- if statements -%}
                {%- if dry_run -%}
                    {{ log(statements, info=true) }}
                {%- else -%}
                    {%- do run_query(statements) -%}
                    {%- do run_query('commit') -%}
                {%- endif -%}
                {%- if table_description -%}{%- do counts.update({'tables': counts['tables'] + 1}) -%}{%- endif -%}
                {%- do counts.update({'columns': counts['columns'] + columns | length}) -%}
            {%- endif -%}
        {%- endif -%}
    {%- endfor -%}

    {{ log(
        "apply_column_comments" ~ (" (dry run, nothing written)" if dry_run else "") ~ ": "
        ~ ("would set " if dry_run else "set ") ~ counts['tables'] ~ " table and " ~ counts['columns'] ~ " column comment(s); "
        ~ "skipped " ~ counts['missing_relations'] ~ " model(s) not in the database, "
        ~ counts['missing_columns'] ~ " documented column(s) the relation lacks, "
        ~ counts['undocumented'] ~ " column(s) with no description",
        info=true
    ) }}
{% endmacro %}


{#- Single-quoted SQL string literal: inner quotes doubled (standard_conforming_strings is on, so backslashes stay). -#}
{% macro apply_column_comments_literal(value) -%}
    '{{ value | replace("'", "''") }}'
{%- endmacro %}


{#- Double-quoted SQL identifier: inner double quotes doubled. -#}
{% macro apply_column_comments_ident(value) -%}
    "{{ value | replace('"', '""') }}"
{%- endmacro %}


{#-
  The COMMENT statements for one relation, one per line, each ending in ';'.
  kind is pg_class.relkind ('v' view, 'm' materialized view, 'f' foreign table, else a table);
  columns is a list of [column_name, description] pairs. Plain Jinja (no dbt context) so tests can render it.
-#}
{% macro apply_column_comments_sql(schema, identifier, kind, table_description, columns) -%}
    {%- set object_type = {'v': 'VIEW', 'm': 'MATERIALIZED VIEW', 'f': 'FOREIGN TABLE'}.get(kind, 'TABLE') -%}
    {%- set relation = apply_column_comments_ident(schema) ~ '.' ~ apply_column_comments_ident(identifier) -%}
    {%- if table_description %}
COMMENT ON {{ object_type }} {{ relation }} IS {{ apply_column_comments_literal(table_description) }};
    {%- endif -%}
    {%- for col in columns %}
COMMENT ON COLUMN {{ relation }}.{{ apply_column_comments_ident(col[0]) }} IS {{ apply_column_comments_literal(col[1]) }};
    {%- endfor -%}
{%- endmacro %}
