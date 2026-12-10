# Practice 6 Report · Bond Energy in Python and SQL

**CE 502 · Week 6** · Name: Suhejb Musliu · Student ID: 1003642 · Date: 2026-12-10

> Files: [`python/bea_starter.py`](python/bea_starter.py) (completed), [`python/test_bea.py`](python/test_bea.py) (unchanged), [`python/part_b.py`](python/part_b.py) (second cut and allocation for Part B). Raw outputs: [`outputs/`](outputs/). Python 3.13, pytest 9.1.1; PostgreSQL 16.10 in the course container.

---

## 1. Part A · Implementation · 4 points

Before implementing ([`outputs/00_pytest_before.txt`](outputs/00_pytest_before.txt)): `8 failed in 0.16s`, all with `NotImplementedError`. After ([`outputs/01_pytest_after.txt`](outputs/01_pytest_after.txt)):

```
test_bea.py::test_affinity_matrix PASSED                                 [ 12%]
test_bea.py::test_bonds PASSED                                           [ 25%]
test_bea.py::test_placing_a3 PASSED                                      [ 37%]
test_bea.py::test_placing_a4 PASSED                                      [ 50%]
test_bea.py::test_order PASSED                                           [ 62%]
test_bea.py::test_split_scores PASSED                                    [ 75%]
test_bea.py::test_best_split PASSED                                      [ 87%]
test_bea.py::test_rotation_finds_middle_cluster PASSED                   [100%]
============================== 8 passed in 0.02s ==============================
```

`python bea_starter.py` reproduces the lecture trace exactly ([`outputs/02_lecture_trace.txt`](outputs/02_lecture_trace.txt)): AA row A2 = `[0, 80, 5, 75]`, cont(A1, A3, A2) = 10,150, cont(A2, A4, A5) = 23,730, order **A1 A3 A2 A4**, AM 3,766 → 34,330, best cut {A1, A3} | {A2, A4} with z = 3,311.

**What each function does:**

- `affinity_matrix` adds the **total** frequency (all sites summed) of every query that uses both attributes. The diagonal uses the same formula.
- `bond` is the column dot product, and 0 if one side is the empty column.
- `cont` = 2·bond(i,k) + 2·bond(k,j) − 2·bond(i,j).
- `bea` tries every slot from left to right and only replaces the best slot on a strictly larger value (`>`), so ties keep the leftmost slot.
- `split_scores` classifies each query as top-only, bottom-only or both.
- `best_split` additionally scans every rotation `order[r:] + order[:r]`.

**Hardest part:** `bea`, because of the end positions and the tie rule. The neighbours of the two end slots must be `None`, so that `bond` returns 0 for the empty columns A0 and A(n+1). The comparison has to be `>` and not `>=`, otherwise a tie moves the column to the rightmost slot. This tie actually happens in Part B, where A4 has two slots with cont = 27,400. The other trap is `affinity_matrix`: using one site's frequency instead of the sum over all sites would make the A2 row `[0, 30, 5, 25]` instead of `[0, 80, 5, 75]`, which `test_affinity_matrix` would catch immediately.

**Why AM rises from 3,766 to 34,330 (6-2 O1):** AM = Σ aff(Ai, Aj) · (aff of the left neighbour + aff of the right neighbour). It rewards orders in which **large affinity values sit next to large values**. BEA's reordering groups the columns that are used together into blocks along the diagonal (here {A1, A3} and {A2, A4}). That is exactly what we want before cutting: a good cut then separates two blocks of strongly related attributes and cuts through as little affinity as possible.

## 2. Part B · Affinity matrix, BEA order and split scores · 2 points

Output of `python bea_starter.py exercise2` ([`outputs/03_exercise2.txt`](outputs/03_exercise2.txt)) and `python part_b.py` ([`outputs/04_part_b_second_cut_allocation.txt`](outputs/04_part_b_second_cut_allocation.txt)).

Total frequencies: Q1 75, Q2 50, Q3 55, Q4 30, Q5 30, Q6 10 (250 accesses per hour in all).

**Affinity matrix** (A1 name, A2 email, A3 gpa, A4 credits, A5 tuition, A6 balance):

| | A1 | A2 | A3 | A4 | A5 | A6 |
|---|---|---|---|---|---|---|
| A1 | 135 | 75 | 30 | 30 | 30 | 30 |
| A2 | 75 | 85 | 0 | 0 | 0 | 10 |
| A3 | 30 | 0 | 80 | 80 | 0 | 0 |
| A4 | 30 | 0 | 80 | 80 | 0 | 0 |
| A5 | 30 | 0 | 0 | 0 | 85 | 85 |
| A6 | 30 | 10 | 0 | 0 | 85 | 95 |

For example, aff(A1, A1) = 135 = Q1 75 + Q4 30 + Q5 30 (every query using name), and aff(A3, A4) = 80 = Q2 50 + Q4 30.

**BEA order: A4 A3 A1 A2 A6 A5** (credits, gpa, name, email, balance, tuition). AM rises from 99,700 to 119,200.

| Step | Winning slot | cont | Other values |
|---|---|---|---|
| Place A3 | before A1 (A0, A3, A1) | 17,700 | 4,500 at the right end, −11,400 between A1 and A2 → order A3 A1 A2 |
| Place A4 | before A3 (A0, A4, A3) | **27,400** | **tie** with (A3, A4, A1) = 27,400; −11,400; 4,500 → order A4 A3 A1 A2 |
| Place A5 | after A2 (A2, A5, A7) | 6,200 | 2,400; 1,800; −9,100; −23,800 → order A4 A3 A1 A2 A5 |
| Place A6 | between A2 and A5 (A2, A6, A5) | 34,300 | 32,400 at the right end; 4,500; … → order A4 A3 A1 A2 A6 A5 |

**The tie for A4:** cont(A0, A4, A3) = cont(A3, A4, A1) = 27,400. The tie rule kept the **leftmost** slot, giving A4 A3 … instead of A3 A4 …. The tie is exact because A3 and A4 have identical columns in AA (both used only by Q2 and Q4). It **does not change the clusters**: in both orders gpa and credits are neighbours, and the cut {A4, A3} | rest is the same as {A3, A4} | rest.

**First cut** (every cut of the BEA order, all 6 queries):

| Cut | CTQ | CBQ | COQ | z |
|---|---|---|---|---|
| {A4} \| {A3, A1, A2, A6, A5} | 0 | 170 | 80 | −6,400 |
| **{A4, A3} \| {A1, A2, A6, A5}** | **50** | **170** | **30** | **7,600** |
| {A4, A3, A1} \| {A2, A6, A5} | 80 | 65 | 105 | −5,825 |
| {A4, A3, A1, A2} \| {A6, A5} | 155 | 55 | 40 | 6,925 |
| {A4, A3, A1, A2, A6} \| {A5} | 165 | 0 | 85 | −7,225 |

The best cut separates the academic block {credits, gpa} (z = **7,600**, matching the check value). Trying all rotations gives the same cut.

**Second cut**, inside the larger block {A1 name, A2 email, A6 balance, A5 tuition}, using only the queries that lie entirely inside it: **Q1** (75), **Q3** (55), **Q5** (30) and **Q6** (10). Q2 and Q4 use gpa/credits and are left out.

| Cut | CTQ | CBQ | COQ | z |
|---|---|---|---|---|
| {A1} \| {A2, A6, A5} | 0 | 65 | 105 | −11,025 |
| **{A1, A2} \| {A6, A5}** | **75** | **55** | **40** | **2,525** |
| {A1, A2, A6} \| {A5} | 85 | 0 | 85 | −7,225 |

The second cut is worth making because its best z = **2,525 is positive**: the queries that the split makes local, Q1 (75) and Q3 (55), outweigh the queries that now need both parts, Q5 + Q6 = 40 (CTQ·CBQ = 4,125 > COQ² = 1,600).

## 3. Part B · Final fragments and allocation · 2 points

| Fragment | Columns (with the key) | Queries it answers alone | Accesses per site (Registry / Finance / Web portal) | Site |
|---|---|---|---|---|
| F1 | sid, gpa, credits | Q2 academic standing | 40 / 0 / 10 | **Registry** |
| F2 | sid, name, email | Q1 directory lookup | 10 / 5 / 60 | **Web portal** |
| F3 | sid, tuition, balance | Q3 billing | 0 / 50 / 5 | **Finance** |

Each fragment goes to the site that uses it most on its own. Registry makes 40 of F1's 50 accesses, the Web portal 60 of F2's 75, and Finance 50 of F3's 55. With this allocation, 180 of the 250 accesses per hour are local to one fragment, at the site that issues most of them. **Still needing a join:** Q4 transcript header (name + gpa + credits: F2 ⋈ F1, 30 per hour, mostly Registry), Q5 invoice (name + tuition + balance: F2 ⋈ F3, 30 per hour, all Finance) and Q6 payment reminder (email + balance: F2 ⋈ F3, 10 per hour). That is **70 accesses per hour (28 %)** that join on `sid`, and they always need **F2**, because name and email are wanted by almost every application.

**Why is name (A1) in the middle of the order (6-3 O2)?** name has affinity with both sides: 30 with gpa and credits (via Q4) and 30 with tuition and balance (via Q5), plus 75 with email (Q1). BEA places it where its bonds to both neighbours are largest, between the academic and the financial block. It is the "bridge" attribute: whichever fragment it ends up in, the queries of the *other* side that need it (Q4 or Q5) will have to join. The remaining joins are exactly the queries that pass through name.

## 4. Part C · SQL output and the remaining join · 2 points

Output of `vertical.sql` ([`outputs/05_vertical_sql.txt`](outputs/05_vertical_sql.txt)):

```
=== Lossless check: both differences must be 0 (EXCEPT treats two NULLs as equal, so the missing GPA compares correctly)
 missing | extra
---------+-------
       0 |     0

=== Completeness: every non-key column is in some fragment
 column_name
-------------
(0 rows)

=== Disjointness: no non-key column in two fragments (expect 0 rows)
 column_name | count
-------------+-------
(0 rows)

=== Cost of a query that spans fragments (Q5 invoice: name + tuition + balance needs F2 ⋈ F3)
 Hash Join
   Hash Cond: (f2.sid = f3.sid)
   ->  Seq Scan on student_f2 f2
   ->  Hash
         ->  Seq Scan on student_f3 f3
```

The reconstruction view F1 ⋈ F2 ⋈ F3 returned all 5 students, including student 5 with a NULL GPA. The lossless check is **0 missing / 0 extra**, so the decomposition is **lossless**. The catalogue checks show **completeness** (every non-key column is in some fragment) and **disjointness** (no non-key column in two fragments).

The script's design is **the same as mine from Part B**: student_f1 = {sid, gpa, credits} at Registry, student_f2 = {sid, name, email} at the Web portal, and student_f3 = {sid, tuition, balance} at Finance. Every fragment must keep `sid`, because the fragments are joined back on the key: without it there would be no way to tell which gpa belongs to which name, and the decomposition would not be lossless. Sharing `sid` does not break disjointness, because the rule only applies to **non-key** attributes. The key is replicated on purpose, and the check excludes it. After fragmentation, the **invoice query Q5** still needs a **hash join F2 ⋈ F3 on sid** (the plan above), 30 times an hour at Finance, together with Q6 (10/h) and Q4 (30/h). In a distributed system each such join ships the `sid, name` column from the Web portal site to Finance or Registry. For 70 of 250 accesses that is acceptable, because each join is a cheap key-to-key hash join. To reduce it, **replicate the small, rarely updated `name` column** into F1 and F3 (F1 = sid, name, gpa, credits; F3 = sid, name, tuition, balance). Q4 and Q5 then become local, which leaves only Q6 (10/h) joining. This **relaxes disjointness**: name is stored three times, and an update to a name must reach every copy.

---

### Declaration

I did this practice myself. Any help (classmates, AI tools, websites) is listed here: Claude AI helped me learn the Bond Energy Algorithm and helped with the Python functions and the report.
