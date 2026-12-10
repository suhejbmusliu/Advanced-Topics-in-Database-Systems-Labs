# Practice 8 · Part D Worksheet: The Taxi Data as Big Data

**Name:** Suhejb Musliu · Data used: **synthetic** data from `make_synthetic_trips.py` (4,999,998 trips, Jan–Mar 2024, same schema as NYC TLC)

## 1. The ten V's

| V | Meaning | Taxi data: your sentence | Evidence |
|---|---|---|---|
| Volume | How much data | One city's yellow taxis produce millions of trips and tens of millions of dollars a month, too much to inspect by hand but still laptop-sized when stored as compressed columns. | Q1: 1,666,666 trips and $55.0 M per month, i.e. ~20 M trips and ~$660 M a year (~54,000 trips a day). 3 Parquet files = 105 MB for 5 M rows × 19 columns. |
| Velocity | How fast it is produced and must be processed | Trips arrive continuously and peak in the evening, so a live system must be sized for the rush hour, not the average. | Q2: 350,835 trips in hour 18 over 91 days ≈ 3,860 per hour ≈ 1 trip per second at the peak, against 38,533 in hour 3 (9× fewer). Part E: a stream answers each minute after ~60 s, a batch only after 300 s. |
| Variety | Structured, semi-structured, unstructured | Trip records come as Parquet (typed columns), the zone lookup as CSV, and in reality GPS, payments and complaints come in other formats. | Q5 joins three Parquet files with `taxi_zone_lookup.csv` in one query; the schema has timestamps, doubles, ints and text (19 columns, `DESCRIBE`). |
| Veracity | How clean and trustworthy | About one row in twenty is physically impossible or incomplete, so every average must filter first. | Q3: 49,698 zero-distance trips, 20,183 negative fares and 179,062 missing passenger counts: **4.98 %** dirty. |
| Value | How useful for decisions | The data answers business questions such as where the expensive trips start and when demand peaks. | Q6: airport pickups average 15.5 miles and $77.80, about 4× a Manhattan trip ($20.49, Q5). My query: Queens trips are 8.3 miles long and 7.2 % are over 20 miles. |
| Variability | Consistency over sources and time | Demand and data quality change over the day, the week and the year, and meanings change between sources (vendors, payment codes). | Q2: 38,533 trips at 03:00 vs 350,835 at 18:00. The synthetic data shows *no* weekday/weekend difference (my query: Manhattan $11.44/mile on both), a sign that it does not model real variability. |
| Visualisation | How to communicate it | Millions of rows must be reduced to a few pictures: an hourly bar chart, a borough map, a monthly trend. | Q2 → 24-bar chart of trips per hour; Q5 → borough choropleth of trips and average fare; Q1 → 3-point monthly trend line. |
| Validity | Correct and fit for the purpose | A column can be accurate and still unfit for a question: the cash tip is not recorded, and the synthetic speeds do not depend on time. | Q4: cash tip = **0.0 %** for 896,192 trips (the meter does not record cash tips). `my_query.py` template: **9.4 mph in every hour**, invalid for a speed analysis. |
| Vulnerability | Security and privacy risk | Exact pick-up/drop-off times and places can re-identify passengers (home, work, clinic) and drivers' incomes. | Each row has exact timestamps to the second plus pickup/dropoff zones; the TLC publishes only zones, not GPS points, to reduce this risk. |
| Volatility | How long it stays relevant / must be kept | A live position is useless after minutes, but trips are needed for monthly reports and must be kept for years for audits. | Part E: a dispatch map needs per-minute answers within ~60 s; Q1 monthly totals are used long after; the TLC keeps trip data published back to 2009. |

## 2. Architecture

A pipeline for a city regulator receiving trip records from ~13,000 taxis in real time (at most a few trips per second at the peak, see Q2).

| Layer | Tool you choose | Why |
|---|---|---|
| Data sources | Taximeters / in-car tablets (T-PEP) sending a JSON event per trip start, end and payment over mobile data (HTTPS/MQTT) | They are where the trip happens; small events (≈1 KB) every few minutes per car. |
| Ingestion | **Apache Kafka** (topics `trip_events`, partitioned by medallion) | Durable, ordered, replayable log; absorbs the evening peak and lets several consumers read the same events. |
| Collector | **Kafka Connect** with a Schema Registry (Avro / JSON schema) | Validates and versions the schema at the door, and writes raw events to the lake without custom code. |
| Processing (batch / stream / both?) | **Both**: **Apache Flink** for streaming (per-minute counts, live alerts); **Spark** (or DuckDB for smaller jobs) nightly for cleaning, de-duplication and monthly aggregates | Flink gives exactly-once windowed aggregates within seconds; batch jobs can reprocess everything with corrected rules (veracity: 5 % dirty rows). |
| Storage | **S3-compatible object store with Parquet / Apache Iceberg tables** (raw, cleaned, aggregated); **PostgreSQL** for curated serving tables | Columnar, compressed, cheap, and readable in place (Part C); Iceberg adds snapshots and schema evolution. PostgreSQL serves small, indexed lookups and transactional reference data. |
| Query & analysis | **Trino** for ad-hoc SQL over the lake; **DuckDB** for analysts' notebooks | Column-store engines read only the columns a query needs (Q2 was 30–57× faster than the row store). |
| Visualisation | **Grafana** for live dashboards (fed by Flink); **Apache Superset** for monthly reports | Grafana refreshes every few seconds; Superset is SQL-based and good for maps and pivot tables. |
| Security (all layers) | TLS everywhere, Kafka ACLs and IAM roles, encryption at rest, pseudonymised medallion/driver IDs, zones instead of GPS in published data | Trip data is personal (vulnerability); least privilege and pseudonymisation limit the damage of a leak. |
| Monitoring (all layers) | **Prometheus + Grafana + alerting** (Kafka consumer lag, Flink checkpoint age, failed rows, data-quality checks) | Shows when the stream falls behind or dirty data spikes, before the dashboards silently go wrong. |

## 3. One decision

**Both (a lambda-style design, moving towards kappa).** The regulator's **live dispatch / congestion dashboard**, trips started per zone per minute, needs a stream: Flink counts each minute as it closes, and Part E shows the stream answering minute 0 after ~63 s while a batch answers only after the last event (~300 s). The **monthly revenue and compliance report** must be exact and reproducible after late, corrected or duplicate records arrive. That is a batch job over the stored Parquet/Iceberg tables, re-run whenever the cleaning rules change. Both read the same Kafka log, so they agree on the data (Part E: same counts), and a kappa design could later replace the batch job by replaying the log through the same stream code.
