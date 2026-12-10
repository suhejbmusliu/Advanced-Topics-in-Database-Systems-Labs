-- CE 502 · Practice 4 · Reflection: one change that gives MORE transparency (own experiment)
-- Run AFTER 03_distributed_sim.sql:
--   docker exec -it ce502-postgres psql -U postgres -d ddb_global -f <this file>
-- Idea: make the fragment predicates known to the GLOBAL layer by declaring the global CUSTOMER as a
-- partitioned table whose partitions are the foreign tables at the two sites. The partition bounds act
-- as the directory of fragment predicates.
DROP TABLE IF EXISTS customer_g CASCADE;
CREATE TABLE customer_g (cno int, cname text, address text, state char(2)) PARTITION BY LIST (state);
CREATE FOREIGN TABLE customer_g_bal PARTITION OF customer_g FOR VALUES IN ('MD','IL')
    SERVER baltimore OPTIONS (schema_name 'public', table_name 'customer');
CREATE FOREIGN TABLE customer_g_nyc PARTITION OF customer_g FOR VALUES IN ('NY','CA')
    SERVER newyork   OPTIONS (schema_name 'public', table_name 'customer');

\echo '=== 1. Fragment pruning: only Baltimore is asked for MD customers'
EXPLAIN (VERBOSE, COSTS OFF) SELECT * FROM customer_g WHERE state = 'MD';

\echo '=== 2. Insert transparency: the user does not name a site, the row is routed by its state'
INSERT INTO customer_g VALUES (12, 'Hudson Valley Tools', 'Poughkeepsie', 'NY');
SELECT tableoid::regclass AS stored_in, * FROM customer_g WHERE cno = 12;

\echo '=== 3. Incompleteness is now detected by the GLOBAL layer, before any site is contacted'
INSERT INTO customer_g VALUES (13, 'Austin Air', 'Austin', 'TX');

\echo '=== clean up the test row'
DELETE FROM customer_g WHERE cno = 12;
DROP TABLE customer_g;
