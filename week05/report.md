# Practice 5 Report · Fragments as Partitions

**CE 502 · Week 5** · Name: Suhejb Musliu · Student ID: 1003642 · Date: 2026-12-10

> Environment: course container `ce502/postgres:16` (PostgreSQL 16.10). Files: [`my_asg.sql`](my_asg.sql) (Part C), [`asg_minterms.py`](asg_minterms.py) (`minterms.py` adapted to ASG). Raw outputs: [`outputs/`](outputs/).
> The template asks for Exercise 1 "on paper". It is typed out here in full. If a handwritten page is required, copy section 1 onto paper and insert a photo.

---

## 1. Part A · Exercise 1 on paper · 3 points

**1. Simple predicates and their applications.**

| Predicate | Comes from |
|---|---|
| p1: loc = 'Montreal' | each office's application reads only its own projects (Montreal site) |
| p2: loc = 'New York' | the New York office's application |
| p3: loc = 'Paris' | the Paris office's application |
| p4: budget ≤ 200000 | an application that treats small projects (≤ 200,000) differently from large ones, e.g. approval / controlling |

**2. Minterms before elimination:** 4 predicates, so 2⁴ = **16** minterms.

**3. Implications** (a project has exactly one location, and only these three offices exist):

- p1 ⇒ ¬p2 ∧ ¬p3 · p2 ⇒ ¬p1 ∧ ¬p3 · p3 ⇒ ¬p1 ∧ ¬p2 (at most one city is true)
- ¬p1 ∧ ¬p2 ⇒ p3 · ¬p1 ∧ ¬p3 ⇒ p2 · ¬p2 ∧ ¬p3 ⇒ p1 (at least one city is true, because loc ∈ {Montreal, New York, Paris})

**4. Contradictory minterms.** p4 is on another attribute and never contradicts the city predicates, so only the 8 combinations of p1, p2, p3 matter, each ×2 for p4:

- two or three cities true at once (p1∧p2∧p3, p1∧p2∧¬p3, p1∧¬p2∧p3, ¬p1∧p2∧p3): 4 × 2 = **8** dropped, because a project has one location;
- no city true (¬p1∧¬p2∧¬p3): 1 × 2 = **2** dropped, because the company has only three offices.

16 − 10 = **6 minterms remain → 6 fragments.** `minterms.py` agrees: "16 minterms before elimination … 6 minterms remain → 6 fragments" ([`outputs/01_minterms_proj.txt`](outputs/01_minterms_proj.txt)).

**5. The six fragments** (using the implications, each minterm simplifies to one city ∧ p4 or ¬p4):

| Fragment | Definition (σ … (PROJ)) | Rows |
|---|---|---|
| PROJ1 | σ loc = 'Montreal' ∧ budget ≤ 200000 (PROJ) | P1 (Instrumentation, 150,000) |
| PROJ2 | σ loc = 'Montreal' ∧ budget > 200000 (PROJ) | P6 (Cloud Migration, 400,000) |
| PROJ3 | σ loc = 'New York' ∧ budget ≤ 200000 (PROJ) | P2 (Database Develop., 135,000) |
| PROJ4 | σ loc = 'New York' ∧ budget > 200000 (PROJ) | P3 (CAD/CAM, 250,000) |
| PROJ5 | σ loc = 'Paris' ∧ budget ≤ 200000 (PROJ) | P5 (Analytics, 180,000) |
| PROJ6 | σ loc = 'Paris' ∧ budget > 200000 (PROJ) | P4 (Maintenance, 310,000) |

**6. Correctness.**

- **Completeness:** every row has exactly one location among the three, and its budget is either ≤ 200000 or not. The 6 kept minterms therefore cover every value combination the domain allows, so every row satisfies one of them. Here all 6 rows are placed (P1…P6).
- **Reconstruction:** each PROJᵢ = σ mᵢ (PROJ) holds full tuples, so PROJ = PROJ1 ∪ PROJ2 ∪ … ∪ PROJ6 rebuilds the relation.
- **Disjointness:** two different minterms differ in at least one predicate, taken as-is in one and negated in the other. No row can make both true, so no row is in two fragments.
- **Tokyo** breaks completeness for *future* rows: it satisfies ¬p1∧¬p2∧¬p3, a minterm that was dropped as contradictory. Fix: add a DEFAULT fragment for the removed "no city" minterms, or add p5: loc = 'Tokyo' and derive the minterms again (section 2).

## 2. Part A · Output of `02_primary.sql` explained · 2 points

Output: [`outputs/02_primary.txt`](outputs/02_primary.txt); the same commands by hand: [`outputs/03_partA3_by_hand.txt`](outputs/03_partA3_by_hand.txt).

| Section | Your output (short) | One sentence: what it proves |
|---|---|---|
| 1. Where each row went | P1→proj1, P6→proj2, P2→proj3, P3→proj4, P5→proj5, P4→proj6 | `tableoid::regclass` shows that LIST (loc) + RANGE (budget) put every project into the fragment its **minterm** predicts, exactly as on paper. |
| 2. Completeness counts | `original 6 · fragmented 6` | **Completeness** for the current rows: no project was left without a fragment. |
| 2b / line 4. The Tokyo error and the DEFAULT fix | `ERROR: no partition of relation "proj_part" found for row … (loc) = (Tokyo)`, then `CREATE TABLE proj_other PARTITION OF proj_part DEFAULT` → `INSERT 0 1`, P7 in `proj_other` | The predicate set is **not complete for future rows**: the minterm "no city is true" was removed as contradictory. The DEFAULT partition represents exactly that removed minterm, so Tokyo now has a fragment. |
| 3. Reconstruction | `in proj, not in fragments 0` · `in fragments, not in proj 0` | **Reconstruction**: PROJ = PROJ1 ∪ … ∪ PROJ6, with nothing missing and nothing extra. |
| 4. Disjointness | `(0 rows)` | **Disjointness**: no `pno` appears in more than one fragment, because the minterms are mutually exclusive. |
| 5 / line 5. Plan for cheap Paris projects | `Seq Scan on proj5 proj_part  Filter: ((budget <= 200000) AND (loc = 'Paris'))` | **Partition pruning**: the planner matches the query predicate against the fragment predicates and reads only PROJ5. In a distributed DB, the query would go to the Paris site only. |

**DEFAULT partition or new predicate p5?** For a company that keeps opening offices, the **DEFAULT partition** is the better safety net: completeness then holds for *any* future location without changing the design, and inserts never fail. When a new office becomes a real site with its own applications, add its predicate (p5: loc = 'Tokyo') and move its rows into a fragment of their own, so they can be allocated there and pruned. In practice, use both: a DEFAULT so nothing is rejected, plus explicit predicates for the offices that have their own site.

## 3. Part B · Derived fragments and the two plans · 2 points

Output: [`outputs/04_derived.txt`](outputs/04_derived.txt), by hand: [`outputs/04_partB_by_hand.txt`](outputs/04_partB_by_hand.txt).

```
=== Site 1 holds PAY1 and EMP1, site 2 holds PAY2 and EMP2
  site  | eno |   ename   |    title    |  sal
 site 1 | E2  | M. Smith  | Syst. Anal. |  95000
 site 1 | E4  | J. Miller | Programmer  |  80000
 site 1 | E5  | B. Casey  | Syst. Anal. |  95000
 site 1 | E8  | J. Jones  | Syst. Anal. |  95000
 site 2 | E1  | J. Doe    | Elect. Eng. | 110000
 site 2 | E3  | A. Lee    | Mech. Eng.  | 105000
 site 2 | E6  | L. Chu    | Elect. Eng. | 110000
 site 2 | E7  | R. Davis  | Mech. Eng.  | 105000
 emp_without_fragment = 0      missing | extra = 0 | 0      in_both = 0

SELECT * FROM emp1;
 eno |   ename   |    title
 E2  | M. Smith  | Syst. Anal.
 E4  | J. Miller | Programmer
 E5  | B. Casey  | Syst. Anal.
 E8  | J. Jones  | Syst. Anal.
```

PAY was fragmented by salary (PAY1 = σ sal ≤ 100000 (PAY) = {Syst. Anal., Programmer}, PAY2 = σ sal > 100000 (PAY) = {Elect. Eng., Mech. Eng.}), and EMP was derived with **semi-joins**: EMPᵢ = EMP ⋉ PAYᵢ (`WHERE EXISTS`). **Completeness** is guaranteed by the **foreign key** `emp.title → pay(title)`: every employee's title exists in PAY, and PAY's fragmentation is complete, so every employee joins with some PAYᵢ (`emp_without_fragment = 0`). **Disjointness** is guaranteed because the join attribute `title` is the **primary key of the owner PAY**: each employee matches exactly one PAY row, so it falls into exactly one PAY fragment (`in_both = 0`). The reconstruction check `0 | 0` shows EMP = EMP1 ∪ EMP2.

**Partition-wise join OFF:**

```
 Hash Join
   Hash Cond: (emp_part.title = pay_part.title)
   ->  Append
         ->  Seq Scan on emp_high emp_part_1
         ->  Seq Scan on emp_low emp_part_2
   ->  Hash
         ->  Append
               ->  Seq Scan on pay_high pay_part_1
               ->  Seq Scan on pay_low pay_part_2
```

**Partition-wise join ON:**

```
 Append
   ->  Hash Join
         Hash Cond: (emp_part_1.title = pay_part_1.title)
         ->  Seq Scan on emp_high emp_part_1
         ->  Hash
               ->  Seq Scan on pay_high pay_part_1
   ->  Hash Join
         Hash Cond: (emp_part_2.title = pay_part_2.title)
         ->  Seq Scan on emp_low emp_part_2
         ->  Hash
               ->  Seq Scan on pay_low pay_part_2
```

With the setting off, all EMP fragments are appended, all PAY fragments are appended, and then *one* big join runs. In a distributed DB, the data of both sites would have to be shipped to one place. With it on, the plan becomes **two small joins**, emp_high ⋈ pay_high and emp_low ⋈ pay_low, and an Append (union) of their results. Because EMP was derived from PAY on the join attribute, matching rows are always in fragments with the same predicate. Each join can therefore run **locally at its own site**, and only the results have to be shipped. This is exactly the benefit of derived horizontal fragmentation.

## 4. Part C · ASG fragments in SQL · 2 points

Predicates q1: dur ≥ 24 (HR) and q2: resp = 'Manager' (project office). Checked with [`asg_minterms.py`](asg_minterms.py) ([`outputs/05_minterms_asg.txt`](outputs/05_minterms_asg.txt)): 4 minterms, all kept, completeness and disjointness OK.

| Minterm | Definition (σ … (ASG)) | Rows (eno, pno) |
|---|---|---|
| m1 | σ dur ≥ 24 ∧ resp = 'Manager' (ASG) | (E5, P2), (E6, P4), (E8, P3) |
| m2 | σ dur ≥ 24 ∧ resp ≠ 'Manager' (ASG) | (E2, P1), (E3, P4), (E7, P3) |
| m3 | σ dur < 24 ∧ resp = 'Manager' (ASG) | (E1, P1) |
| m4 | σ dur < 24 ∧ resp ≠ 'Manager' (ASG) | (E2, P2), (E3, P3), (E4, P2), (E1, P6), (E5, P5) |

**Contradictory minterms? None.** q1 and q2 are on **different attributes** (`dur` and `resp`), so there is no implication between them: a manager can have a short or a long assignment, and so can a non-manager. All four combinations are satisfiable and in fact non-empty in the data (3 + 3 + 1 + 5 = 12 rows).

**SQL** ([`my_asg.sql`](my_asg.sql)): `PARTITION BY LIST (resp)` with a partition `FOR VALUES IN ('Manager')` (q2) and a **DEFAULT** partition (¬q2, also for future values such as 'Tester'). Each is sub-partitioned `BY RANGE (dur)` with `FROM (MINVALUE) TO (24)` (¬q1; the upper bound is exclusive) and `FROM (24) TO (MAXVALUE)` (q1). The leaves are `asg_mgr_long` = m1, `asg_oth_long` = m2, `asg_mgr_short` = m3, `asg_oth_short` = m4.

Output ([`outputs/06_my_asg.txt`](outputs/06_my_asg.txt)):

```
=== Where did each assignment go?
   fragment    | eno | pno |    resp    | dur
 asg_mgr_short | E1  | P1  | Manager    |  12
 asg_mgr_long  | E5  | P2  | Manager    |  24
 asg_mgr_long  | E6  | P4  | Manager    |  48
 asg_mgr_long  | E8  | P3  | Manager    |  40
 asg_oth_short | E1  | P6  | Engineer   |  20
 asg_oth_short | E2  | P2  | Analyst    |   6
 asg_oth_short | E3  | P3  | Consultant |  10
 asg_oth_short | E4  | P2  | Programmer |  18
 asg_oth_short | E5  | P5  | Analyst    |  15
 asg_oth_long  | E2  | P1  | Analyst    |  24
 asg_oth_long  | E3  | P4  | Engineer   |  48
 asg_oth_long  | E7  | P3  | Engineer   |  36
=== Reconstruction: both differences must be 0
 missing | extra
       0 |     0
=== Disjointness: expect 0 rows
(0 rows)
```

Every row is in the fragment of its minterm. Note E2-P1 and E5-P2 with exactly 24 months, which went to the "long" side because `dur ≥ 24` includes 24. **Reconstruction** holds (0 missing, 0 extra), and **disjointness** holds (0 rows). Extra checks in the same file: a new responsibility 'Tester' with 0 months was routed to `asg_oth_short` (completeness for future rows, thanks to DEFAULT and MINVALUE). `WHERE dur >= 24` scans only the two "long" fragments, and `WHERE resp = 'Manager'` only the two manager fragments, so both applications benefit from **pruning**.

**Third predicate q3: dur ≥ 12. Is {q1, q2, q3} still minimal? No.** A predicate is relevant only if it splits a fragment into parts that some application accesses *differently*. The access patterns only distinguish long (≥ 24) from short assignments, and managers from others. No application treats 12–23 months differently from 0–11 months. q3 would split m3 and m4 into "12–23" and "< 12" ([`outputs/05_minterms_asg_with_q3.txt`](outputs/05_minterms_asg_with_q3.txt): 6 fragments, one of them empty), but both halves have the same access probability for every application. So q3 is not relevant, and keeping it makes the set non-minimal: more, smaller fragments with no benefit.

## 5. Part C · Owner choice for ASG · 1 point

ASG should be **derived from PROJ**. Rule 1 says to follow the join used by more applications, weighted by frequency. The join with PROJ runs 400 + 60 = **460 times a day** (project dashboard, project cost report), and the join with EMP only 30 + 10 = **40 times a day** (HR appraisals, payroll check). With ASGᵢ = ASG ⋉ PROJᵢ, every assignment is stored at the site of its project, so the 460 daily joins with PROJ become local, partition-wise joins. The price is paid by the 40 daily joins with EMP. EMP is fragmented differently (by PAY), so those joins cross sites and need data to be shipped, which is acceptable at a tenth of the frequency. The derived fragments stay **disjoint** because the join attribute `pno` is the **primary key of the owner PROJ**: each assignment matches exactly one project and therefore exactly one PROJ fragment. **Completeness** follows from the foreign key `asg.pno → proj`.

---

### Declaration

I did this practice myself. Any help (classmates, AI tools, websites) is listed here: I used Claude AI to understand minterms and partitioning and to help me write the fragmentation SQL and the report.
