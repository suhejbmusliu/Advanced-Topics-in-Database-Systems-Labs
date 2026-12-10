# Practice 4 Report · A Two-Site Database

**CE 502 · Week 4** · Name: Suhejb Musliu · Student ID: 1003642 · Date: 2026-12-10

> Environment: course container `ce502/postgres:16` (PostgreSQL 16.10). Files: [`my_answers.sql`](my_answers.sql), [`adh-worksheet.md`](adh-worksheet.md), [`improvement_partitioned_global.sql`](improvement_partitioned_global.sql). Raw outputs: [`outputs/`](outputs/).

---

## 1. Part A · Relational algebra ↔ SQL · 3 points

My answers are in [`my_answers.sql`](my_answers.sql). The full output of `psql -d week04 -f /kit/labs/week04/my_answers.sql` is in [`outputs/02_my_answers.txt`](outputs/02_my_answers.txt).

| Item | Relational algebra | SQL (short) | Rows returned | One sentence: how it is evaluated / what to watch out for |
|---|---|---|---|---|
| 1 | σ cost > 10 (PART) | `SELECT * FROM part WHERE cost > 10` | 3 (tool chest, sensor, controller) | A selection filters whole tuples; it keeps the key, so no duplicates can appear and `DISTINCT` is not needed. |
| 2 | π cname, state (CUSTOMER) | `SELECT DISTINCT cname, state FROM customer` | 9 | A projection in RA is a set, so `DISTINCT` is needed. Here it removes nothing, because names are unique, but SQL would keep duplicates if two customers shared a name and state. |
| 3 | π pname (σ manufacturer = 'Acme Inc.' (PART)) | `SELECT DISTINCT pname FROM part WHERE manufacturer = 'Acme Inc.'` | 2 (thingamabob, widget) | Select first, then project; `DISTINCT` because two Acme parts could share a name. |
| 4 | π cno (CUSTOMER) − π cno (ORDERS) | `SELECT cno FROM customer EXCEPT SELECT cno FROM orders` | **1 (cno 9)** | Set difference needs union-compatible inputs (one `int` column each); `EXCEPT` removes the duplicates of ORDERS' 16 rows itself. Customer 9 (Inner Harbor Bakery) has no orders. |
| 5 | π pname (PART ⋈ σ state = 'CA' (MANUFACTURER)) | `SELECT DISTINCT p.pname FROM part p JOIN manufacturer m ON p.manufacturer = m.manufacturer WHERE m.state = 'CA'` | 2 (controller, sensor) | The natural join is on `manufacturer`, the only common column; pushing the selection onto MANUFACTURER before the join keeps the join input small. |
| 6 | π cname (σ state = 'MD' ∨ state = 'NY' (CUSTOMER)) | given | 5 | One selection with a disjunctive predicate, then a projection. Equivalent to π cname (σ MD (CUSTOMER)) ∪ π cname (σ NY (CUSTOMER)), which in a distributed setting is the union of two horizontal fragments. |
| 7 | π pno (σ qty ≥ 100 (ORDERS)) ∩ π pno (σ cost < 5 (PART)) | given | 3 (pno 10, 14, 15) | Each side is selected and projected to the single column `pno` so that they are union-compatible; `INTERSECT` is set intersection and removes the duplicate 14 (ordered 200 and 500). |
| 8 | π cname, pname, qty ((CUSTOMER ⋈ ORDERS) ⋈ PART) | given | 16 | Two equi-joins along the foreign keys (cno, then pno). Every order matches exactly one customer and one part, so the result has one row per order (16). |
| 9 | π cname, manufacturer (CUSTOMER ⋈θ MANUFACTURER), θ: CUSTOMER.state = MANUFACTURER.state | given | 9 | A theta join (equi-join) on `state`, which is not a key/foreign-key pair: it pairs each customer with the manufacturer in the same state. Here every state has exactly one manufacturer, so there are 9 rows. |
| 10 | π cname, pname, qty (CUSTOMER ⋈ ORDERS ⋈ PART ⋈ π manufacturer (σ state = 'MD' (MANUFACTURER))) | explicit `JOIN … ON` + `WHERE m.state = 'MD'` | **5** | The selection uses the **manufacturer's** state ("parts made in Maryland"), not the customer's. A natural join over all four tables would also equate `customer.state = manufacturer.state` and return only 3 rows (Maryland customers buying Maryland parts). Projecting MANUFACTURER onto its key before joining, or writing the join conditions explicitly, avoids that. |

Output of item 10, right and wrong:

```
--- 10. customer name, part name and quantity for parts made by manufacturers in Maryland
       cname       |    pname    | qty
-------------------+-------------+-----
 Albany Builders   | widget      |  60
 Annapolis Marine  | widget      |  15
 Chesapeake Supply | thingamabob |  20
 Chesapeake Supply | widget      | 100
 Springfield Works | thingamabob |  10
(5 rows)

--- 10 (wrong, for comparison). NATURAL JOIN over all four tables also equates customer.state = manufacturer.state
 Annapolis Marine  | widget      |  15
 Chesapeake Supply | thingamabob |  20
 Chesapeake Supply | widget      | 100
(3 rows)
```

The wrong version silently drops Albany Builders (NY) and Springfield Works (IL), the only two non-Maryland customers who bought Acme parts.

## 2. Part B · Two sites, one global schema · 3 points

`03_distributed_sim.sql` ([`outputs/03_distributed_sim.txt`](outputs/03_distributed_sim.txt)) placed customers 1, 2, 5, 6 (MD, IL) at Baltimore and 3, 4, 7, 8 (NY, CA) at New York. The global Maryland-manufacturer query returned the same **5 rows** as Part A item 10.

**View definition** (`\d+ customer` in `ddb_global`, [`outputs/04_global_queries.txt`](outputs/04_global_queries.txt)):

```
View definition:
 SELECT customer.cno, customer.cname, customer.address, customer.state
   FROM bal.customer
UNION ALL
 SELECT customer.cno, customer.cname, customer.address, customer.state
   FROM nyc.customer;
```

The global CUSTOMER is rebuilt from its **horizontal fragments with union** (CUSTOMER = CUSTOMER_bal ∪ CUSTOMER_nyc), because each fragment holds a subset of the *rows* with all columns. `UNION ALL` is enough instead of `UNION`, because the fragment predicates (MD/IL vs NY/CA) are disjoint, so there are no duplicates to remove and the sort/hash for duplicate elimination is skipped.

**Plan with Remote SQL:**

```
 Append
   ->  Foreign Scan on bal.customer customer_1
         Remote SQL: SELECT cno, cname, address, state FROM public.customer WHERE ((state = 'MD'))
   ->  Foreign Scan on nyc.customer customer_2
         Remote SQL: SELECT cno, cname, address, state FROM public.customer WHERE ((state = 'MD'))
```

Each site received its own SQL statement with the selection **pushed down** (`WHERE state = 'MD'`), so filtering happens at the site and only matching rows travel over the "network". New York is still queried, although its CHECK constraint (`state IN ('NY','CA')`) means it can never hold a Maryland customer. The global layer only sees two foreign tables and a view, and it has no **directory** of fragment predicates, so it cannot prune New York and pays a useless remote round trip.

**The two INSERTs:**

```
INSERT INTO bal.customer VALUES (10, 'Peoria Pumps', 'Peoria', 'IL');
INSERT 0 1
INSERT INTO nyc.customer VALUES (11, 'Austin Air',   'Austin', 'TX');
ERROR:  new row for relation "customer" violates check constraint "customer_state_check"
DETAIL:  Failing row contains (11, Austin Air, Austin, TX).
CONTEXT:  remote SQL command: INSERT INTO public.customer(cno, cname, address, state) VALUES ($1, $2, $3, $4)
SELECT count(*) FROM customer;   → 9
```

Illinois satisfies Baltimore's **fragment predicate** `state IN ('MD','IL')`, so the remote INSERT succeeded. Texas belongs to *no* fragment: New York's predicate rejected it **at the remote site** (see the `CONTEXT: remote SQL command`), and Baltimore's would have too. So the fragmentation is not **complete** for the value TX, and some valid global row has nowhere to go. The global count is 9 = the 8 customers the script copied to the sites + Peoria Pumps. Customer 9 (Inner Harbor Bakery) from the single-site database was never copied to either site.

## 3. Part C · A/D/H worksheet · 2 points

Also in [`adh-worksheet.md`](adh-worksheet.md).

| # | System | A | D | H | Justification (one sentence) |
|---|---|---|---|---|---|
| 1 | A single PostgreSQL server used by a web application | A0 | D0 | H0 | One DBMS holds all data; nothing to be autonomous from, nothing distributed (calling the app–server link D1 is arguable, but no data is spread over sites). |
| 2 | Our `ddb_global` lab setup | A1 | D1 | H0 | Each site is a complete database that can be used on its own (I inserted directly into `bal.customer`) and only agreed to be read via a foreign-data wrapper. `ddb_global` is a client sending Remote SQL to two servers, all PostgreSQL 16. |
| 3 | PostgreSQL + Citus, one table sharded over 4 worker nodes | A0 | D2 | H0 | The coordinator plans every query and owns the metadata, so the workers are not independent databases. The shards are spread over all nodes, which all run PostgreSQL + Citus. |
| 4 | A MongoDB sharded cluster | A0 | D2 | H0 | Shards, config servers and `mongos` form one logical database with one shard key and balancer. The data is spread over many shards, all MongoDB. |
| 5 | Apache Cassandra, 6 peer nodes in 2 data centres | A0 | D2 | H0 | Identical peers on one token ring, no master: any node coordinates, and data is partitioned and replicated across both DCs under one schema. |
| 6 | Trino over MySQL, PostgreSQL and Parquet files in S3 | A2 | D1 | H1 | The sources do not know Trino exists and keep their own schemas and transactions (a multidatabase system). Trino is a client of three different engines and data models. |
| 7 | University library (Oracle) + student system (SQL Server) behind a federated view layer | A1 | D1 | H1 | A classic federated DB: both systems keep serving their own applications but export part of their schema (A2 is defensible because neither was changed). The view layer is a client of two servers from different vendors. |
| 8 | Google Spanner | A0 | D2 | H0 | One globally distributed DBMS with one schema and externally consistent transactions. Data splits are Paxos-replicated across zones, all running the same software. |

## 4. Reflection: transparency in `ddb_global` · 2 points

| Transparency | Queries | Updates | Evidence from Part B |
|---|---|---|---|
| **Logical data independence** | Yes | Partly | Applications query the global views `customer`, `orders`, `part`, `manufacturer`. A site could add a column without breaking them, but a renamed or removed site column breaks the view and must be fixed by hand. |
| **Physical data independence** | Yes | Yes | Indexes, storage and file layout at each site are invisible: the global layer only sees rows coming back from Remote SQL. |
| **Network transparency** | Yes | Yes | Host, port and password live in `CREATE SERVER` / `CREATE USER MAPPING`. The user never opens a connection to a site, and `postgres_fdw` ships the SQL. |
| **Location transparency** | Yes | **No** | `SELECT * FROM customer` works without knowing where a customer is. To insert, I had to write `bal.customer` or `nyc.customer`, i.e. know the site. |
| **Fragmentation transparency** | Yes (but inefficient) | **No** | The `UNION ALL` view rebuilds CUSTOMER from its fragments, but the global layer does not know the predicates, so New York is scanned for MD customers. `INSERT INTO customer …` fails: `cannot insert into view "customer" … Views containing UNION … are not automatically updatable` ([`outputs/04_global_queries.txt`](outputs/04_global_queries.txt)). |
| **Replication transparency** | **No** | **No** | The MD replica at New York must be named explicitly (`nyc.customer_md_replica`), and the global `part`/`manufacturer` views always read Baltimore's copy, never the closer one. My own test ([`outputs/05_replication_gap.txt`](outputs/05_replication_gap.txt)): after `UPDATE bal.customer SET cname = 'Chesapeake Supply Co.' WHERE cno = 1`, the replica still said `Chesapeake Supply`. Nothing propagates updates, so the copies diverge. |

So `ddb_global` gives full network and physical independence and decent query transparency, but almost none for updates. The user has to know the fragmentation and the sites, and keep replicas consistent by hand.

**One change that gives more transparency** (tested in [`improvement_partitioned_global.sql`](improvement_partitioned_global.sql), output in [`outputs/06_improvement_partitioned_global.txt`](outputs/06_improvement_partitioned_global.txt)): define the global CUSTOMER as a **partitioned table whose partitions are the foreign tables**, `PARTITION BY LIST (state)` with `FOR VALUES IN ('MD','IL') SERVER baltimore` and `FOR VALUES IN ('NY','CA') SERVER newyork`. The partition bounds become the **directory of fragment predicates**. The global layer can then do three new things. First, it **prunes** fragments: the MD query becomes a single `Foreign Scan on customer_g_bal`, and New York is no longer contacted. Second, it **routes inserts** without the user naming a site: `INSERT INTO customer_g VALUES (12, …, 'NY')` was stored in `customer_g_nyc`. Third, it rejects an incomplete value (TX) **globally**, with `no partition of relation "customer_g" found for row`, before any site is contacted. Replication transparency would still need more, for example triggers or logical replication from Baltimore's MD customers to New York's replica.

---

### Declaration

I did this practice myself. Any help (classmates, AI tools, websites) is listed here: Claude AI helped me learn postgres_fdw and the relational algebra, and helped with the SQL answers and the report.
