-- #3697: a table the planner has no statistics for gets guessed plans; one 46-row table turned a 4-minute build into 9+
-- hours. reltuples = -1 is "never analyzed"; rows with no pg_statistic entry is an index build or a cut-off ANALYZE.
-- Fix: dbt run-operation analyze_missing_statistics.
-- The size check keeps empty tables out; a partitioned parent holds no rows itself (relkind 'p').
select n.nspname as schema_name, c.relname as table_name
from pg_class as c
join pg_namespace as n on n.oid = c.relnamespace
where c.relkind = 'r'
  and pg_relation_size(c.oid) > 0
  and (
      c.reltuples = -1
      or (c.reltuples > 0 and not exists (select 1 from pg_statistic as s where s.starelid = c.oid))
  )
  and n.nspname in ('gold', 'intermediate', 'seeds')
