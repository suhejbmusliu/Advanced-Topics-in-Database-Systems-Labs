# CE 502 · Advanced Topics in Database Systems · Labs

Practices 1–8 of CE 502 (International Balkan University). The lab kit comes from the course repository [afnhsn-ibu/ce502-db](https://github.com/afnhsn-ibu/ce502-db) (`kit/labs/weekNN`).

Every week folder contains:

- `report.md`, the report written from that week's `report-template.md`;
- `outputs/`, the raw output of every step, as it was captured from the terminal;
- any file the lab asks the student to write (SQL answers, Python code).

| Week | Practice | Report |
|---|---|---|
| 1 | Inside the WAL: log volume, pg_waldump, full-page images, ROLLBACK | [week01/report.md](week01/report.md) |
| 2 | Backup & recovery: pg_dump/pg_restore, RTO/RPO, runbook, point-in-time recovery | [week02/report.md](week02/report.md) · [runbook](week02/runbook.md) |
| 3 | Concurrency: deadlock, non-repeatable read, lost update, phantom, write skew; lost update in Python | [week03/report.md](week03/report.md) |
| 4 | Distributed DB: relational algebra ↔ SQL, two sites with postgres_fdw, A/D/H classification | [week04/report.md](week04/report.md) |
| 5 | Horizontal fragmentation: minterms, LIST/RANGE partitions, derived fragmentation, ASG design | [week05/report.md](week05/report.md) |
| 6 | Vertical fragmentation: Bond Energy Algorithm in Python (8/8 tests), STUDENT design, fragments in SQL | [week06/report.md](week06/report.md) |
| 7 | Data warehousing: star schema, ETL, OLAP (roll-up … CUBE, iceberg), materialised view timing, snowflake | [week07/report.md](week07/report.md) |
| 8 | Big data: DuckDB on Parquet vs PostgreSQL (row vs column store, index test), 10 V's, pipeline design, batch vs stream | [week08/report.md](week08/report.md) · [worksheet](week08/worksheet.md) |

All labs ran against the course container `ce502/postgres:16` (PostgreSQL 16.10), started with `docker compose up -d --build` from the course kit.
