-- #3697: a non-empty table the planner has no row count for (reltuples = -1) gets guessed plans; one 46-row table turned
-- a 4-minute build into 9+ hours. Fix: dbt run-operation analyze_missing_statistics.
-- The size check keeps empty tables out; a partitioned parent holds no rows itself (relkind 'p').
select n.nspname as schema_name, c.relname as table_name
from pg_class as c
join pg_namespace as n on n.oid = c.relnamespace
where c.relkind = 'r'
  and c.reltuples = -1
  and pg_relation_size(c.oid) > 0
  and n.nspname in ('gold', 'intermediate', 'seeds')
