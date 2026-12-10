# Practice 7 Report · From OLTP to a Star Schema and a Cube

**CE 502 · Week 7** · Name: Suhejb Musliu · Student ID: 1003642 · Date: 2026-12-10

> Environment: course container `ce502/postgres:16` (PostgreSQL 16.10), data from `generate_sales.py` (seed 502). Files: [`my_snowflake.sql`](my_snowflake.sql), [`olap_extras.sql`](olap_extras.sql) (my queries for the OLAP questions). Raw outputs: [`outputs/`](outputs/).

---

## 0. ETL check (required first)

```
=== ETL check: units and dollars must be identical in both rows ===
 source | units  |   dollars
--------+--------+--------------
 oltp   | 391728 | 140177214.35
 dw     | 391728 | 140177214.35
```

Both rows are identical, and identical to the reference values, so the ETL lost and duplicated no order line ([`outputs/03_etl.txt`](outputs/03_etl.txt)). It loaded 731 days, 20 items, 4 locations, 12 branches and **200,000** fact rows. Generator: `Wrote 120,181 orders and 200,000 order lines`.

## 1. Star schema · 2 points

```mermaid
erDiagram
    dim_time     ||--o{ fact_sales : "time_key"
    dim_item     ||--o{ fact_sales : "item_key"
    dim_branch   ||--o{ fact_sales : "branch_key"
    dim_location ||--o{ fact_sales : "location_key"

    fact_sales {
        int time_key FK
        int item_key FK
        int branch_key FK
        int location_key FK
        text customer_group "junk dimension"
        int units_sold "MEASURE"
        numeric dollars_sold "MEASURE"
    }
    dim_time {
        int time_key PK "yyyymmdd"
        date full_date
        int day
        text day_of_week
        int month
        text month_name
        text quarter
        int year
    }
    dim_item {
        int item_key PK
        text item_name
        text brand
        text item_type
        text supplier
    }
    dim_branch {
        int branch_key PK
        text branch_name
        text branch_type
    }
    dim_location {
        int location_key PK
        text city
        text province_or_state
        text country
    }
```

Plain-text version, for printing:

```
                 dim_time (PK time_key)                     dim_item (PK item_key)
                 full_date, day, day_of_week,               item_name, brand, item_type, supplier
                 month, month_name, quarter, year                 │
                        │                                         │
                        └──────────┐                ┌─────────────┘
                              ┌────┴────────────────┴────┐
                              │        fact_sales        │
                              │ FK time_key              │
                              │ FK item_key              │
                              │ FK branch_key            │
                              │ FK location_key          │
                              │    customer_group (junk) │
                              │ ──────── measures ────── │
                              │    units_sold            │
                              │    dollars_sold          │
                              └────┬────────────────┬────┘
                        ┌──────────┘                └─────────────┐
                 dim_branch (PK branch_key)                 dim_location (PK location_key)
                 branch_name, branch_type                   city, province_or_state, country
```

**Grain:** one row per **order line**: one item sold in one order on one day, at one branch in one city. That gives 200,000 facts, one per row of `oltp.order_line`.

**Hierarchies:**

- **Time:** day → month → quarter → year (and day → day_of_week).
- **Location:** city → province_or_state → country.
- **Item:** item → brand → item_type, or item → supplier.
- **Branch:** branch → branch_type (flagship / mall / outlet).

## 2. OLAP questions Q2–Q11 · 4 points (0.4 each)

Output of `04_olap.sql`: [`outputs/04_olap.txt`](outputs/04_olap.txt); my additional queries: [`outputs/05_olap_extras.txt`](outputs/05_olap_extras.txt).

| Query | Your answer |
|---|---|
| Q2 Roll-up | We climbed the **location** hierarchy from city to country (Canada 2025: 28,762,642.70; USA 2025: 41,773,927.80), skipping province_or_state. The four cities' cells are summed into two countries, so the cube gets coarser on one dimension while year stays. Another possible roll-up on **time**: day → month → quarter → year, for example dollars by quarter instead of by month. |
| Q3 Drill-down | We went down the time hierarchy from 2025 Q4 to its months: October 5.72 M, November 7.76 M, **December 10.23 M**. December is the biggest because the generator gives it `MONTH_WEIGHT` **1.8**, against 1.0 for October and 1.4 for November (holiday shopping). That predicts 1.8 / 4.2 = 42.9 %, and the measured share of December in Q4 is **43.2 %** (October 24.1 %, November 32.7 %). The small difference comes from weekend days, weighted 1.25, and random noise. |
| Q4 Slice | The **time** dimension is fixed to one value (2025 Q1). The cube has 4 dimensions (time, item, branch, location), so **3 are left**. The query shows two of them (city × item_type = 16 cells) and aggregates branch away. A slice cuts one plane out of the cube; it is the special case of a dice with a single value on one dimension. |
| Q5 Dice | A sub-cube with restrictions on **three dimensions**: time ∈ {2025 Q1, 2025 Q2}, location ∈ {Toronto, Vancouver}, item_type ∈ {computer, phone}. It can have at most 2 × 2 × 2 = **8 cells**, and all 8 are non-empty (for example Q1 · Toronto · computer = 1,417,518.00). The check cell New York · computer · 2025 Q4 is a dice with one value on every dimension: **4,326,980** ✓. |
| Q6 Pivot | The **numbers are the same** as a plain `GROUP BY city, item_type` (16 rows, one per cell, e.g. Chicago computer = 7,910 k in both). Only the **layout** changed: the pivot rotates the item_type axis into **columns** with `sum(...) FILTER (WHERE item_type = …)`, giving a 4 × 4 cross-tab that is easier to read and compare. Rewritten the other way round (item types as rows, cities as columns), it gives `computer: 7910 / 12617 / 7614 / 6468`, `home entertainment: 2466 / 3902 / 2398 / 1995` and so on; the query is in [`olap_extras.sql`](olap_extras.sql). |
| Q7 ROLLUP | `ROLLUP (country, city)` added **3 rows**: 2 subtotals (Canada (all cities) 28,762,643; USA (all cities) 41,773,928) and 1 grand total (70,536,571), on top of the 4 city rows. `ROLLUP(a, b)` produces the grouping sets **(a, b), (a), ()**, i.e. n + 1 = 3 levels along the hierarchy. It never produces (b) alone, because a city without its country makes no sense in a hierarchy. |
| Q8 CUBE | On 2 dimensions CUBE produces 2² = **4 cuboids**: (quarter, type) with 16 cells, (quarter) with 4, (type) with 4, and () with 1, 25 rows in all. On 4 dimensions it would be 2⁴ = **16** cuboids. `grouping_id` is the bit vector of `GROUPING(quarter, item_type)`: bit = 1 means "aggregated over". **3** = binary 11 means both are aggregated, so it is the **apex** cell, the grand total of 2025 (70,536,571). 1 = all types per quarter, 2 = all quarters per type. |
| Q9 GROUPING SETS | It computes only the 3 groupings we need, `(item_type)`, `(branch_type)` and `()`, which gives 4 + 3 + 1 = **8 rows**. A full `CUBE (item_type, branch_type)` also computes the base cuboid item_type × branch_type (12 cells), **20 rows** in total (measured). That is extra aggregation work and output that nobody asked for. With more dimensions the gap grows exponentially (2ⁿ cuboids vs the few you need). |
| Q10 Materialised view | The view is a **stored copy** of one cuboid (year, month, city, item_type: 384 cells). When new sales are loaded into `fact_sales` the view does **not** change and becomes **stale**: it still shows the old totals. `REFRESH MATERIALIZED VIEW mv_month_city_type;` must run **at the end of every ETL load**, after the fact rows are inserted and checked (ETL check) and before analysts query. With a unique index it can run `CONCURRENTLY`, so readers are not blocked. |
| Q11 Iceberg | The cube (year, city, brand) has **165 cells**. At `count(*) >= 1000`, **161** remain; at **5,000**, only **66** remain. Most cells disappear because the **finest cuboid** is sparse: the 80 year × city × brand cells hold 844–6,991 lines each, and only 6 of them reach 5,000. Coarser cuboids (city, year, brand alone, the apex) sum many base cells and all pass. Support shrinks quickly as you add dimensions, which is why iceberg cubes compute only the frequent "tip" and prune the rest (Apriori property: if a cell fails, all its descendants fail too). |

## 3. Measured result: fact table vs materialised view · 1 point

`05_mv_timing.sql` was run 3 times ([`outputs/06_mv_timing_run1.txt`](outputs/06_mv_timing_run1.txt) … `run3.txt`): 28.2 / 27.6 / 26.9 ms on the fact table and 0.130 / 0.127 / 0.101 ms on the view. The last run:

| Query on | Execution Time (ms) |
|---|---|
| `fact_sales` (two joins) | **26.919** |
| `mv_month_city_type` | **0.101** |

Both answers were identical (all 8 `same = t`). The view was about **270× faster**. The fact-table plan scans all **200,000** fact rows (a parallel seq scan, 100,000 per worker), hash-joins them with `dim_time` and `dim_location`, and aggregates. The view plan reads **384 pre-aggregated cells** with no join and rolls month and item_type up to year and city. This is **partial materialisation**: one cuboid, (year, month, city, type), is computed in advance, and any coarser question on those dimensions rolls up from it instead of from the base data.

What it costs in return:

- **Storage:** 64 kB here, but each extra materialised cuboid adds space, and the full cube grows as 2ⁿ.
- **Refresh time:** at every load, plus the risk of **stale answers** if a refresh is missed.
- **Limited answers:** it can only answer questions whose dimensions are in the view. "Dollars by branch type" is impossible, because it has no branch column (its columns are year, month, city, item_type, units, dollars, n_lines). Questions by day or by brand also need the fact table.

`REFRESH MATERIALIZED VIEW` should run as the last step of each ETL load.

## 4. Snowflake · 2 points

[`my_snowflake.sql`](my_snowflake.sql), output in [`outputs/07_my_snowflake.txt`](outputs/07_my_snowflake.txt):

```sql
CREATE TABLE dim_supplier (
  supplier_key  serial PRIMARY KEY,
  supplier_name text UNIQUE NOT NULL
);
INSERT INTO dim_supplier (supplier_name)
SELECT DISTINCT supplier FROM dim_item ORDER BY supplier;                       -- INSERT 0 5

CREATE TABLE dim_item_sf (
  item_key      int  PRIMARY KEY,
  item_name     text NOT NULL,
  brand         text NOT NULL,
  item_type     text NOT NULL,
  supplier_key  int  NOT NULL REFERENCES dim_supplier
);
INSERT INTO dim_item_sf (item_key, item_name, brand, item_type, supplier_key)
SELECT i.item_key, i.item_name, i.brand, i.item_type, s.supplier_key
FROM dim_item i JOIN dim_supplier s ON s.supplier_name = i.supplier;            -- INSERT 0 20

-- Star (one join)
SELECT i.supplier, round(sum(f.dollars_sold)) AS dollars
FROM fact_sales f JOIN dim_item i USING (item_key)
GROUP BY 1 ORDER BY 2 DESC;

-- Snowflake (two joins)
SELECT s.supplier_name AS supplier, round(sum(f.dollars_sold)) AS dollars
FROM fact_sales f
JOIN dim_item_sf i  USING (item_key)
JOIN dim_supplier s USING (supplier_key)
GROUP BY 1 ORDER BY 2 DESC;
```

```
=== Star: dollars by supplier ===               === Snowflake: dollars by supplier ===
      supplier      | dollars                         supplier      | dollars
--------------------+----------                --------------------+----------
 North Distribution | 62836421                  North Distribution | 62836421
 Global Mobile      | 43553780                  Global Mobile      | 43553780
 Pacific Imports    | 20485878                  Pacific Imports    | 20485878
 Delta Supply       |  7018753                  Delta Supply       |  7018753
 SafeHome Wholesale |  6282383                  SafeHome Wholesale |  6282383

=== Check: the two answers are identical (expect 0 rows in both directions) ===   (0 rows)
```

Both outputs are identical, and identical to the reference star answer. The snowflake needs **one more join** (fact → item → supplier) because the supplier name is no longer stored in the item dimension: it has been normalised into its own table and is reached through `supplier_key`. In return the snowflake **removes redundancy**. Each supplier name is stored once (5 rows) instead of once per item (20 rows), so renaming a supplier is a one-row update that cannot leave inconsistent copies. With wide supplier attributes (address, contact, terms) it would also save real space.

---

### Declaration

I did this practice myself. Any help (classmates, AI tools, websites) is listed here: I used Claude AI for learning star schemas and OLAP, and for help with the snowflake SQL, the queries and the report.
