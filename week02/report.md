# Practice 2 Report · Backup and Restore

**CE 502 · Week 2** · Name: Suhejb Musliu · Student ID: 1003642 · Date: 2026-12-10

> Environment: course container `ce502/postgres:16` (PostgreSQL 16.10), Docker Desktop on Windows 11. Raw output of every step: [`outputs/`](outputs/). Runbook: [`runbook.md`](runbook.md).

---

## 1. Part A: backup and restore measurements · 2 points

| Measurement | Your value |
|---|---|
| Database size (`00_create_shop.sql`) | 11 MB (5,000 customers, 50,000 orders) |
| Backup time (`pg_dump -Fc`) | 0.152 s (finished 2026-12-10 20:45:52 UTC) |
| Dump file size | 539 KB |
| Restore time (`pg_restore` into `shop_restored`) | 0.160 s |

```
Backup time: 0.152 s
Backup finished at: 2026-12-10 20:45:52 UTC   <- write this down (it decides your RPO)
Dump file size: 539K
215; 1259 16452 TABLE public customers postgres
217; 1259 16460 TABLE public orders postgres
3359; 0 16460 TABLE DATA public orders postgres
3212; 2606 16466 CONSTRAINT public orders orders_pkey postgres
3213; 2606 16467 FK CONSTRAINT public orders orders_customer_id_fkey postgres
```

The backup took 0.15 s and the restore 0.16 s, so for a database this small both are almost instant. The time that matters in a real incident is spent elsewhere (section 3). The dump is about **20 times smaller** than the database (539 KB vs 11 MB) for three reasons. It contains no indexes: the table of contents only lists `CONSTRAINT … orders_pkey`, a *definition* that `pg_restore` rebuilds. It contains no free space, dead row versions, page headers, per-row tuple headers or visibility map. And custom format (`-Fc`) compresses the data with zlib. So a logical backup holds **definitions (DDL) plus the row data as COPY text**, not the data files. It is portable across versions and platforms and allows restoring single tables, but the restore must re-insert every row and rebuild every index.

## 2. Part A: row counts before and after · 2 points

| Point in time | Database | Orders | Total amount |
|---|---|---|---|
| After setup | shop | 50,000 | 12,630,282.36 |
| After the accident (`DELETE … WHERE id % 2 = 0`) | shop | 25,000 | 6,330,127.88 |
| After restore | shop_restored | 50,000 | 12,630,282.36 |
| After repair (step 5, copy back only missing rows) | shop | 50,000 | 12,630,282.36 |

```
shop            orders: 25000   total amount: 6330127.88
shop_restored   orders: 50000   total amount: 12630282.36
...
INSERT 0 25000
 orders_after_repair | total_amount
               50000 |  12630282.36
```

The restored copy has the same order count **and** the same total amount, to the cent, as the setup output. Since `setseed` makes the data deterministic, this proves the restore is complete. The count alone could match even with wrong amounts, but the total would not. The accident was a committed human error, which crash recovery cannot undo. Only a copy taken *before* the mistake could bring the rows back. Restoring into a **new** database (`shop_restored`) and then copying back only the 25,000 missing rows with `dblink` repaired `shop` without touching the 25,000 surviving orders.

## 3. RTO and RPO · 2 points

**Measured RTO.** The restore itself took 0.160 s. In a real incident the other parts dominate:

| Part of the recovery | Estimated time |
|---|---|
| Noticing the problem and deciding to restore (customer complaint / monitoring alert, on-call DBA paged, impact assessed, decision taken with the product owner) | 30–60 min |
| Restoring the backup (measured, `pg_restore` into `shop_restored`) | 0.16 s (seconds to hours for a real-size database) |
| Checking the restored copy (counts, totals, a few business queries, compare with the damaged DB) | 10–15 min |
| Switching the application / copying rows back (run `03_repair_from_restored.sql`, re-enable writes, smoke test) | 10–15 min |
| **Total RTO** | **≈ 1 – 1.5 hours** |

So the RTO is driven by people and process, not by `pg_restore`. That is why a tested runbook matters more than a faster restore tool.

**RPO of a nightly pg_dump: up to 24 hours.** A dump is a snapshot of one moment. Example: the dump runs at 02:00, customers place orders all day, and at 01:55 the next night someone runs the DELETE. The dump from 02:00 the previous night is the newest copy, so almost 24 hours of orders are lost. Rows deleted that were created after the backup are in neither the dump nor the damaged database. In our run, the 3 orders inserted after the backup (Part B) are **not** in `shop_restored` (`orders_after_50000 = 0`, [`outputs/08_pitr_extra_checks.txt`](outputs/08_pitr_extra_checks.txt)).

To bring the RPO down to minutes, I would combine a physical **base backup** with **continuous WAL archiving** (`archive_mode = on`, plus `archive_timeout = 60s` so a WAL file is archived at least every minute even when traffic is low). With that, **point-in-time recovery** can rebuild the database at any second up to the last archived WAL file, as Part B shows. A streaming replica, ideally synchronous, reduces data loss from a *server failure* to almost zero. But it does not protect against human error, because the DELETE is replicated to it immediately. Replication is not backup.

## 4. Recovery runbook · 2 points

See [`runbook.md`](runbook.md): 8 numbered steps with exact commands and a check after each step.

## 5. Bonus, Part B: point-in-time recovery · +2 points

| Item | Your value |
|---|---|
| Base backup size | 80 MB (`pg_basebackup -Fp -X stream -c fast`, `backup successfully verified`) |
| Recovery target time | `2026-12-10 20:46:10 UTC` |
| Orders in the recovered server | 50,003 (newest id 50003, total 12,630,949.02) |
| Recovery time (start + replay) | 3.997 s |

```
[690] LOG:  starting point-in-time recovery to 2026-12-10 20:46:10+00
[690] LOG:  restored log file "000000010000000000000006" from archive
[690] LOG:  restored log file "000000010000000000000007" from archive
[690] LOG:  restored log file "000000010000000000000008" from archive
[690] LOG:  recovery stopping before commit of transaction 4846, time 2026-12-10 20:46:12.779836+00
[690] LOG:  selected new timeline ID: 2
[690] LOG:  archive recovery complete

 orders | newest_order | total_amount
  50003 |        50003 |  12630949.02
Compare with the live server, where orders no longer exists:
f
```

The base backup (80 MB) is much larger than the dump (0.5 MB) because it is a byte copy of the whole cluster: every database (`postgres`, `lab`, `shop`, `shop_restored`, the template databases), all indexes, free space, dead tuples and the WAL needed to make the copy consistent. The **3 orders inserted after the base backup are present** (ids 50001–50003 with amounts 111.11, 222.22, 333.33) because their changes were in WAL files 6–8 in the archive. Recovery replayed those files on top of the base backup, which is exactly the *redo* phase from Lesson 1-3, driven by the archive instead of `pg_wal`. The **DROP did not come back**. It was transaction 4846, committed at 20:46:12.78, after the target of 20:46:10. Recovery stops *before* the first commit later than the target, so that commit was never applied. A **timeline** is a numbered branch of the WAL history. When the recovered server was promoted it switched to timeline 2, so its future WAL files (`00000002…`) can never be confused with the old timeline 1, in which the table was dropped. Both histories stay in the archive, and a later recovery can choose which one to follow.

Note on the target time: the script prints a target 2 seconds *after* the 3 inserts and 2 seconds *before* the DROP. Choosing a time after 20:46:12 would have replayed the DROP as well.

---

### Not done

The streaming-replication demo (`replication-demo/`) is marked optional in the README and carries no points, so I did not run it.

### Declaration

I did this practice myself. Any help (classmates, AI tools, websites) is listed here: Claude AI helped me understand backup, restore and PITR, and helped with the recovery steps and the report text.
