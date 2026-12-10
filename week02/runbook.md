# Recovery Runbook · `shop` database · accidental data loss

> Written **before** the incident, for a colleague who must act alone under stress. Exact commands, one check after every step.

| Field | Value |
|---|---|
| System | `shop` on container `ce502-postgres` (PostgreSQL 16) |
| Scenario covered | Rows deleted (`DELETE` / `UPDATE` without a correct `WHERE`) or a table dropped by mistake, committed. Not a hardware failure. |
| Backups available | Nightly logical dump `pg_dump -Fc` in `/backup/shop.dump`; physical base backup in `/backup/base` + continuous WAL archive in `/archive` |
| Target RTO / RPO | RTO ≤ 1.5 h · RPO ≤ 1 min with PITR (≤ 24 h if only the dump is usable) |
| Owner and escalation contact | On-call DBA → database team lead → head of IT (contacts in the on-call sheet) |
| Last tested | 2026-12-10, by Suhejb Musliu: `pg_restore` 0.16 s, PITR replay 4.0 s (lab-size database) |

## Steps

| # | Action (exact command or decision) | Check before moving on | Time |
|---|---|---|---|
| 1 | **Stop the damage.** Put the application in maintenance mode and block new writes: `docker exec -it ce502-postgres psql -U postgres -d lab -c "ALTER DATABASE shop SET default_transaction_read_only = on"`, then end open sessions: `… -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='shop' AND pid <> pg_backend_pid()"` | New connections show `SHOW default_transaction_read_only;` = `on`; no application errors other than "read-only" | 5 min |
| 2 | **Record what happened and when.** Write down the exact statement, which tables, and the time of the mistake (from the application log, or `grep` the server log). Pick a **recovery target time** a few seconds *before* it, with time zone. | Two people agree on the target time. Write it in the incident log. | 10 min |
| 3 | **Do not touch `/backup` and `/archive`.** Force the last WAL file into the archive: `docker exec -it ce502-postgres psql -U postgres -d lab -c "SELECT pg_switch_wal()"` | `… -c "SELECT last_archived_wal, failed_count FROM pg_stat_archiver"` shows a new file and `failed_count = 0` | 2 min |
| 4 | **Restore somewhere new, never over `shop`.** Preferred (RPO ≈ 0): PITR to a second server: `docker exec -u postgres ce502-postgres bash /kit/labs/week02/scripts/06_pitr_restore.sh "<target time>"`. Fallback if the archive is unusable: `docker exec -u postgres ce502-postgres bash /kit/labs/week02/scripts/03_restore.sh` (restores the nightly dump into `shop_restored`). | PITR log shows `recovery stopping before commit …` and `archive recovery complete`; or `pg_restore` ends without errors | 5–30 min |
| 5 | **Check the restored copy.** Count rows and sum amounts in the affected tables; run 2–3 business queries (latest orders, one known customer). PITR: `docker exec -it -u postgres ce502-postgres psql -p 5434 -d shop -c "SELECT count(*), max(id), sum(amount) FROM orders"` | Counts and totals are plausible: equal to the last known good values, plus orders since the backup. The damaged rows are present. **If not:** repeat step 4 with an earlier target time. | 10–15 min |
| 6 | **Bring the data back.** Small loss: copy back only the missing rows (`docker exec -it ce502-postgres psql -U postgres -d shop -f /kit/labs/week02/sql/03_repair_from_restored.sql`, adapting the source to the recovered server). Dropped table or wide damage: dump the table from the recovered server (`pg_dump -p 5434 -t orders shop`) and restore it into `shop`, or switch the application to the recovered copy. | `SELECT count(*), sum(amount) FROM orders` in `shop` equals the value checked in step 5 | 10–15 min |
| 7 | **Reopen for writes.** `… -c "ALTER DATABASE shop SET default_transaction_read_only = off"`, end maintenance mode, run the application smoke test (place and read one test order). | Smoke test passes; error rate in monitoring back to normal | 5 min |
| 8 | **Clean up and take a fresh backup.** Stop the PITR server: `docker exec -u postgres ce502-postgres bash /kit/labs/week02/scripts/07_cleanup_pitr.sh`; take a new dump and a new base backup (`01_logical_backup.sh`, `04_base_backup.sh`). | `backup successfully verified`; dump size plausible (~0.5 MB for this size) | 5 min |

## After the incident

- **Who must be informed?** The application owner and support team (what was lost, and for how long the shop was read-only), the IT manager, and the data-protection officer if personal data was lost or exposed.
- **What is written in the incident log?** Timeline (mistake, detection, decision, restore start/end, reopen), the statement that caused it, the target time used, the rows lost and recovered, the measured RTO and RPO, and what went well or badly with this runbook.
- **What change prevents this from happening again?** No direct production access with a superuser for scripts; separate credentials and connection strings for test and production (the accident was a test script run against production); risky changes run inside `BEGIN … COMMIT` with a row-count check; delayed replica or `archive_timeout` reviewed; this runbook tested again every quarter.
