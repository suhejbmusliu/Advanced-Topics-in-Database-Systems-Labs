# Practice 8 Report · DuckDB vs PostgreSQL

**CE 502 · Week 8** · Name: Suhejb Musliu · Student ID: 1003642 · Date: 2026-12-10

> Data used: ☐ real NYC TLC data (Jan–Mar 2024) ☒ **synthetic data** (rows: **4,999,998**; `make_synthetic_trips.py`, fixed seed, 3 Parquet files of ~35 MB each)
> Environment: Python 3.13 with DuckDB 1.5.6; PostgreSQL 16.10 in the course container (Docker Desktop, Windows 11). Files: [`python/my_query.py`](python/my_query.py), [`worksheet.md`](worksheet.md). Raw outputs: [`outputs/`](outputs/).

---

## 1. Part B · Six queries and your own · 3 points

`python python/01_duckdb_queries.py` ([`outputs/01_duckdb_queries.txt`](outputs/01_duckdb_queries.txt)): 4,999,998 rows read in place from Parquet. All six queries took 0.31 s together.

| Query | Key result (numbers with units) | V it shows | Your observation (one or two sentences) |
|---|---|---|---|
| Q1 trips and revenue per month | 1,666,666 trips and $55.0 M per month (Jan $55,003,758; Feb $55,003,269; Mar $55,001,645) | Volume | That is ~20 M trips and ~$660 M a year, or ~54,000 trips and ~$1.8 M a day, from one city's yellow cabs. The perfectly equal months show that the data is synthetic: real February has fewer days. |
| Q2 busiest hours | 18:00 → 350,835 trips, 17:00 → 350,379, 16:00 → 330,718 (over 91 days) | Velocity | The peak is ~3,860 trips per hour ≈ 1 per second, about 9× the 03:00 level (38,533), so ingestion and processing must be sized for 18:00, not the daily average. |
| Q3 dirty rows | 49,698 zero-distance, 20,183 negative fare, 179,062 missing passengers out of 4,999,998 → **4.98 %** | Veracity | Without a filter, negative fares lower the average fare and zero-distance trips make the fare-per-mile infinite, so every metric needs `WHERE fare_amount > 0 AND trip_distance > 0` first. |
| Q4 tip % by payment | card 3,884,435 trips, **19.0 %** tip; cash 896,192 trips, **0.0 %** | Value / validity | *Is the 0 % cash tip true?* No: the meter only records **card** tips, and a cash tip goes straight into the driver's pocket. The column is valid for "how much do card users tip", but **not valid** for "who tips more, cash or card". |
| Q5 join with zones CSV | Manhattan 3,956,703 trips, avg fare $20.49; **Queens 695,004, $45.77**; Brooklyn $20.58; Bronx $20.55 | Variety | One query joins Parquet trips with a CSV lookup table, two formats without any loading. The Queens average is more than twice the others because **JFK and LaGuardia are in Queens** (Q6: ~306,000 airport pickups at ~$77.80), which pulls up the average. |
| Q6 airports | JFK 153,441 trips, 15.5 mi, $77.80; LaGuardia 153,130 trips, 15.5 mi, $77.77 | Value | Airport trips are 6× longer and ~4× more expensive than the average Manhattan trip. That insight is worth money to fleet operators (where to position cabs), the airports and the city (taxi stands, pricing of flat fares), and to competitors such as ride-hailing apps. |

**My own query** ([`python/my_query.py`](python/my_query.py), output [`outputs/03_my_query.txt`](outputs/03_my_query.txt)). Revenue per mile, average length and the share of trips over 20 miles, by pickup borough and weekday vs weekend, on clean trips:

```sql
SELECT z.Borough,
       CASE WHEN dayofweek(t.tpep_pickup_datetime) IN (0, 6) THEN 'weekend' ELSE 'weekday' END AS day_type,
       count(*) AS trips, round(avg(t.trip_distance), 2) AS avg_miles,
       round(sum(t.total_amount) / sum(t.trip_distance), 2) AS revenue_per_mile,
       round(100.0 * count(*) FILTER (WHERE t.trip_distance > 20) / count(*), 2) AS pct_over_20_miles
FROM trips t JOIN zones z ON t.PULocationID = z.LocationID
WHERE t.trip_distance > 0 AND t.fare_amount > 0 AND t.passenger_count IS NOT NULL
  AND z.Borough IN ('Manhattan', 'Queens', 'Brooklyn', 'Bronx', 'Staten Island')
GROUP BY 1, 2 ORDER BY revenue_per_mile DESC;
```

```
   Borough     | day_type |  trips  | avg_miles | revenue_per_mile | pct_over_20_miles
 Manhattan     | weekday  | 2696711 |      2.51 |            11.44 |              0.14
 Manhattan     | weekend  | 1078289 |      2.51 |            11.44 |              0.14
 ...
 Queens        | weekend  |  188921 |      8.34 |             7.39 |              7.20
 Queens        | weekday  |  474217 |      8.32 |             7.38 |              7.25
(10 rows, 0.23 s)
```

**V: value (and validity).** Short city trips earn **$11.44 per mile** and Queens trips only **$7.38**, although Queens trips cost more in total. Fixed parts of the fare (base fare, surcharges, taxes) are spread over 3× more miles (8.3 vs 2.5), and 7.2 % of Queens trips are over 20 miles. For a driver, two short Manhattan trips can pay better per mile than one airport run. The weekday and weekend values are identical in every borough, which once again shows that the synthetic data is not valid for questions about time patterns. With real data I would expect weekend differences.

## 2. Part C · PostgreSQL vs DuckDB · 3 points

`python python/02_postgres_compare.py`, run twice as the README suggests ([run 1](outputs/04_postgres_compare_run1.txt), [run 2](outputs/04_postgres_compare_run2.txt)); the second run is shown:

```
Sample: 1,000,000 rows. PostgreSQL COPY load: 2.4 s, table size 166 MB. DuckDB load: none (it reads the Parquet files in place).

query                 PostgreSQL (s)  DuckDB (s)   ratio
Q1 per month                   0.425       0.016   26.1x
Q2 busiest hours               0.343       0.006   57.1x
Q3 dirty data                  0.067       0.005   13.0x
Q4 tip by payment              0.088       0.006   15.1x
Q5 by borough                  0.066       0.007    9.4x
Q6 airports                    0.039       0.006    6.9x
TOTAL                          1.028       0.046   22.4x
```

(Run 1: load 2.2 s, total ratio 25.9×, Q1 46.0×, Q2 35.9×. With the index in place, `--skip-load`: total 18.7×, Q2 42.1×; see [`outputs/06_postgres_compare_with_index.txt`](outputs/06_postgres_compare_with_index.txt).)

| Question | Your answer (2–4 sentences each) |
|---|---|
| 1. Load time, and why DuckDB needed no load step | PostgreSQL needed **2.2–2.4 s** to `COPY` the 1,000,000-row sample, plus `VACUUM ANALYZE`, and the result is a **166 MB** heap table. That is about 8× larger than the same rows in Parquet (~21 MB: 35 MB per 1.67 M rows), because every row carries a ~24-byte tuple header and nothing is compressed. DuckDB needed **no load** because Parquet already is a typed, columnar, compressed format with its schema and min/max statistics in the file footer. DuckDB reads it **in place** (schema-on-read), so the files are the storage. |
| 2. Largest speed-up, explained with row vs column storage | **Q2 busiest hours: 57.1×** (run 2; 35.9× in run 1, and Q1 was close behind). Q2 needs **one column out of 19** (`tpep_pickup_datetime`). PostgreSQL is a **row store**: rows sit together on 8 kB pages, so it must read all 166 MB, unpack each tuple and evaluate `extract(hour …)` one row at a time. DuckDB is a **column store**: it reads only the compressed pick-up column, a few MB, and processes it in **vectors** of 2,048 values with tight, cache-friendly loops. The fewer columns a query touches, the bigger the gap. Q5 and Q6 (9.4×, 6.9×) touch more columns and do a join, so the ratio is smaller. |
| 3. Did the index make Q1 faster? Why or why not? (time before / after, plan) | **No.** Q1 took **332 / 355 ms before** and **291 / 460 ms after** `CREATE INDEX ON trips (tpep_pickup_datetime)`, which is the same within run-to-run noise. The plan is still `GroupAggregate → Sort → Seq Scan on trips` ([`outputs/05_index_test.txt`](outputs/05_index_test.txt)). Q1 aggregates **every** row, so reading the table sequentially is cheaper than 1,000,000 random index lookups. By contrast, a **selective** query, the 480 trips between 08:00 and 09:00 on 15 Jan, used an `Index Only Scan using trips_tpep_pickup_datetime_idx` and took **0.185 ms**. Indexes serve OLTP-style lookups, not full-table analytics. |
| 4. When would you still choose PostgreSQL? | For the **operational** system: many concurrent users inserting and updating trips, payments or driver records. That needs ACID transactions with isolation levels and row locks (Week 3), durability through the WAL and crash recovery (Week 1), backups, PITR and replication (Week 2), constraints and foreign keys, and fast **indexed point lookups** ("this trip", "this driver"). DuckDB is an embedded, single-process analytical engine with one writer, which is great for scans over files but not a multi-user transactional server. A typical design uses both: PostgreSQL for OLTP, exporting to Parquet, and DuckDB/Trino for analytics. |

## 3. Part D · Worksheet · 3 points

Also in [`worksheet.md`](worksheet.md).

### The ten V's

| V | Taxi data: your sentence | Evidence |
|---|---|---|
| Volume | Millions of trips and tens of millions of dollars a month, still laptop-sized as compressed columns. | Q1: 1,666,666 trips and $55.0 M per month (~20 M trips and ~$660 M a year); 105 MB of Parquet for 5 M rows × 19 columns. |
| Velocity | Trips arrive continuously and peak in the evening; size for the peak. | Q2: 350,835 trips at 18:00 over 91 days ≈ 1 trip/s at peak, 9× the 03:00 level. Part E: stream answers after ~60 s, batch after 300 s. |
| Variety | Parquet trips, CSV zones; in reality also GPS, payments and complaints. | Q5 joins three Parquet files with a CSV in one query; 19 typed columns. |
| Veracity | About one row in twenty is impossible or incomplete. | Q3: **4.98 %** dirty (49,698 zero distance, 20,183 negative fare, 179,062 missing passengers). |
| Value | It answers where expensive trips start and when demand peaks. | Q6: airport trips 15.5 mi, $77.80; my query: Queens $7.38/mile vs Manhattan $11.44/mile. |
| Variability | Load and meaning change over time and sources. | Q2: 38,533 trips at 03:00 vs 350,835 at 18:00; the synthetic data has *no* weekday/weekend variation (my query). |
| Visualisation | Reduce millions of rows to a few pictures. | Q2 → hourly bar chart; Q5 → borough map; Q1 → monthly trend. |
| Validity | A column can be accurate and still unfit for a question. | Q4: cash tip 0.0 % (not recorded); template: 9.4 mph in every hour (synthetic speeds are not valid for traffic analysis). |
| Vulnerability | Exact times and places can re-identify passengers and drivers. | Every row has pick-up/drop-off times to the second plus zones. |
| Volatility | Live positions expire in minutes; trips are kept for years. | Part E per-minute answers for dispatch; Q1 monthly totals for long-term reports. |

### Pipeline (city regulator, ~13,000 taxis in real time)

| Layer | Tool | Why |
|---|---|---|
| Data sources | Taximeters / in-car tablets sending JSON trip events over mobile data | Where the trip happens; small events every few minutes per car. |
| Ingestion | Apache Kafka, partitioned by medallion | Durable, ordered, replayable; absorbs the 18:00 peak; many consumers. |
| Collector | Kafka Connect + Schema Registry | Validates and versions the schema; lands raw events in the lake. |
| Processing | **Both**: Apache Flink (stream) + Spark / DuckDB nightly (batch) | Per-minute aggregates within seconds; batch reprocessing with cleaning rules for the 5 % dirty rows. |
| Storage | Object store with Parquet / Apache Iceberg; PostgreSQL for serving tables | Columnar and readable in place (Part C); PostgreSQL for small indexed lookups. |
| Query & analysis | Trino; DuckDB for analysts | Column engines were 7–57× faster than the row store here. |
| Visualisation | Grafana (live), Apache Superset (reports) | Second-level refresh vs SQL-driven maps and pivot tables. |
| Security | TLS, Kafka ACLs/IAM, encryption at rest, pseudonymised IDs, zones not GPS | Trip data is personal (vulnerability). |
| Monitoring | Prometheus + Grafana alerts on consumer lag, checkpoint age, data quality | Detect a lagging stream or a spike in dirty data early. |

### Batch, stream or both?

**Both.** A **live congestion/dispatch dashboard** (trips started per zone per minute) needs a **stream**: Part E shows the stream answering each minute ~60 s after it starts, while the batch answers only after the last event (~300 s), which is useless for dispatch. The **monthly revenue and compliance report** must be exact and reproducible after late or corrected records, so it is a **batch** job over the stored Parquet tables. Both read the same Kafka log and therefore agree (Part E: identical counts), and a kappa design could later replace the batch job by replaying the log through the same streaming code.

## 4. Clarity · 1 point

Every number above has its unit (trips, $, miles, %, s, ms, MB) and a sentence that says what it shows. Only key rows are shown; the full outputs are linked in [`outputs/`](outputs/).

---

### Optional: Part E · batch vs stream ([`outputs/07_stream_vs_batch.txt`](outputs/07_stream_vs_batch.txt))

```
158 events over 5 minutes
minute  batch count  answer at (s)  stream count  answer at (s)
     0           29          299.7            29           63.1
     1           40          299.7            40          121.9
     4           32          299.7            32          299.7
```

Both give the same counts. A live dispatch map needs the stream (answer after ~1 minute), and a monthly report can use the batch.

### Declaration

I did this practice myself. Any help (classmates, AI tools, websites) is listed here: Claude AI helped me understand row vs column storage and helped with my DuckDB query, the timings, the worksheet and the report.
