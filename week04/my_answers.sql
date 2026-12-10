-- CE 502 · Practice 4 · Part A · My answers
-- Name: Suhejb Musliu   Student ID: ______________
--
-- Run:
--   docker exec -it ce502-postgres psql -U postgres -d week04 -f /kit/labs/week04/my_answers.sql
-- Items 1-5: SQL.  Items 6-10: relational algebra in the comment AND the SQL, so the output appears.

\echo '--- 1. σ cost > 10 (PART)'
-- A selection keeps whole rows and cannot create duplicates (pno is the key), so no DISTINCT is needed.
SELECT * FROM part WHERE cost > 10;

\echo '--- 2. π cname, state (CUSTOMER)'
-- A projection in RA returns a SET: DISTINCT removes duplicate (cname, state) pairs.
SELECT DISTINCT cname, state FROM customer ORDER BY cname;

\echo '--- 3. π pname (σ manufacturer = ''Acme Inc.'' (PART))'
SELECT DISTINCT pname FROM part WHERE manufacturer = 'Acme Inc.' ORDER BY pname;

\echo '--- 4. π cno (CUSTOMER) − π cno (ORDERS)        (check: exactly one row)'
-- Both sides are union-compatible (one int column); EXCEPT is set difference and removes duplicates.
SELECT cno FROM customer
EXCEPT
SELECT cno FROM orders;

\echo '--- 5. π pname (PART ⋈ σ state = ''CA'' (MANUFACTURER))'
-- The natural join is on the only common column, manufacturer.
SELECT DISTINCT p.pname
FROM part p JOIN manufacturer m ON p.manufacturer = m.manufacturer
WHERE m.state = 'CA'
ORDER BY p.pname;

\echo '--- 6. algebra: π cname (σ state = ''MD'' ∨ state = ''NY'' (CUSTOMER))'
-- algebra: π cname (σ state = 'MD' ∨ state = 'NY' (CUSTOMER))
--      equivalently  π cname (σ state = 'MD' (CUSTOMER)) ∪ π cname (σ state = 'NY' (CUSTOMER))
SELECT cname FROM customer WHERE state = 'MD' OR state = 'NY';

\echo '--- 7. algebra: π pno (σ qty >= 100 (ORDERS)) ∩ π pno (σ cost < 5 (PART))'
-- algebra: π pno (σ qty >= 100 (ORDERS)) ∩ π pno (σ cost < 5 (PART))
SELECT pno FROM orders WHERE qty >= 100 INTERSECT SELECT pno FROM part WHERE cost < 5;

\echo '--- 8. algebra: π cname, pname, qty (CUSTOMER ⋈ ORDERS ⋈ PART)'
-- algebra: π cname, pname, qty ((CUSTOMER ⋈ ORDERS) ⋈ PART)
--   (natural joins on cno and on pno; these are the only common columns of each pair)
SELECT c.cname, p.pname, o.qty FROM customer c JOIN orders o ON c.cno = o.cno JOIN part p ON p.pno = o.pno;

\echo '--- 9. algebra: π cname, manufacturer (CUSTOMER ⋈ CUSTOMER.state = MANUFACTURER.state MANUFACTURER)'
-- algebra: π cname, manufacturer (CUSTOMER ⋈θ MANUFACTURER),  θ: CUSTOMER.state = MANUFACTURER.state
--   (here the natural join would give the same result, because state is the only common column)
SELECT c.cname, m.manufacturer FROM customer c JOIN manufacturer m ON c.state = m.state;

\echo '--- 10. customer name, part name and quantity for parts made by manufacturers in Maryland'
-- algebra: π cname, pname, qty ( CUSTOMER ⋈ ORDERS ⋈ PART ⋈ π manufacturer (σ state = 'MD' (MANUFACTURER)) )
--   The selection is on the MANUFACTURER's state. Projecting MANUFACTURER onto its key before the join
--   removes its "state" column, so the natural join can no longer equate it with CUSTOMER.state.
SELECT c.cname, p.pname, o.qty
FROM customer c
JOIN orders o       ON o.cno = c.cno
JOIN part p         ON p.pno = o.pno
JOIN manufacturer m ON m.manufacturer = p.manufacturer
WHERE m.state = 'MD'
ORDER BY c.cname, p.pname;

\echo '--- 10 (wrong, for comparison). NATURAL JOIN over all four tables also equates customer.state = manufacturer.state'
SELECT cname, pname, qty
FROM customer NATURAL JOIN orders NATURAL JOIN part NATURAL JOIN manufacturer
WHERE state = 'MD'
ORDER BY cname, pname;
