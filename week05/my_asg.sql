-- CE 502 · Practice 5 · Part C · My fragmentation of ASG
-- Name: Suhejb Musliu   Student ID: ______________
--
-- Run:
--   docker exec -it ce502-postgres psql -U postgres -d week05 -f /kit/labs/week05/my_asg.sql
-- Predicates:  q1: dur >= 24     q2: resp = 'Manager'
-- Minterms (none is contradictory: q1 and q2 are on different attributes, so all 4 combinations can occur)
--   m1 = q1 ∧ q2    : dur >= 24 AND resp =  'Manager'   -> asg_mgr_long
--   m2 = q1 ∧ ¬q2   : dur >= 24 AND resp <> 'Manager'   -> asg_oth_long
--   m3 = ¬q1 ∧ q2   : dur <  24 AND resp =  'Manager'   -> asg_mgr_short
--   m4 = ¬q1 ∧ ¬q2  : dur <  24 AND resp <> 'Manager'   -> asg_oth_short

DROP TABLE IF EXISTS asg_part CASCADE;

-- 1. Create asg_part and its partitions (one leaf partition per minterm)
--    Level 1: LIST (resp) gives q2. The DEFAULT partition is "¬q2": every resp other than 'Manager',
--             including values that do not exist yet, so completeness also holds for future rows.
--    Level 2: RANGE (dur) gives q1. The upper bound is exclusive, so [MINVALUE, 24) is dur < 24
--             and [24, MAXVALUE) is dur >= 24.
CREATE TABLE asg_part (
    eno   text,
    pno   text,
    resp  text NOT NULL,
    dur   int  NOT NULL,
    PRIMARY KEY (eno, pno, resp, dur)   -- a PK on a partitioned table must include the partition keys
) PARTITION BY LIST (resp);

CREATE TABLE asg_mgr PARTITION OF asg_part FOR VALUES IN ('Manager') PARTITION BY RANGE (dur);
CREATE TABLE asg_oth PARTITION OF asg_part DEFAULT                   PARTITION BY RANGE (dur);

CREATE TABLE asg_mgr_short PARTITION OF asg_mgr FOR VALUES FROM (MINVALUE) TO (24);        -- m3
CREATE TABLE asg_mgr_long  PARTITION OF asg_mgr FOR VALUES FROM (24)       TO (MAXVALUE);  -- m1
CREATE TABLE asg_oth_short PARTITION OF asg_oth FOR VALUES FROM (MINVALUE) TO (24);        -- m4
CREATE TABLE asg_oth_long  PARTITION OF asg_oth FOR VALUES FROM (24)       TO (MAXVALUE);  -- m2

-- 2. Load the data
INSERT INTO asg_part SELECT * FROM asg;

\echo '=== Where did each assignment go?'
SELECT tableoid::regclass AS fragment, eno, pno, resp, dur FROM asg_part ORDER BY fragment, eno, pno;

\echo '=== Rows per fragment'
SELECT tableoid::regclass AS fragment, count(*) FROM asg_part GROUP BY 1 ORDER BY 1;

\echo '=== Reconstruction: both differences must be 0'
SELECT (SELECT count(*) FROM (SELECT * FROM asg EXCEPT SELECT * FROM asg_part) a) AS missing,
       (SELECT count(*) FROM (SELECT * FROM asg_part EXCEPT SELECT * FROM asg) b) AS extra;

\echo '=== Disjointness: expect 0 rows'
SELECT eno, pno, count(DISTINCT tableoid) FROM asg_part GROUP BY eno, pno HAVING count(DISTINCT tableoid) > 1;

\echo '=== Completeness for future rows: a new responsibility and a 0-month assignment still find a fragment'
BEGIN;
INSERT INTO asg_part VALUES ('E4', 'P5', 'Tester', 0), ('E7', 'P6', 'Manager', 60);
SELECT tableoid::regclass AS fragment, * FROM asg_part WHERE (eno, pno) IN (('E4','P5'), ('E7','P6'));
ROLLBACK;

\echo '=== Pruning: HR reads long assignments -> only the two "long" fragments are scanned'
EXPLAIN (COSTS OFF) SELECT * FROM asg_part WHERE dur >= 24;

\echo '=== Pruning: the project office reads managers -> only the two manager fragments are scanned'
EXPLAIN (COSTS OFF) SELECT * FROM asg_part WHERE resp = 'Manager';
