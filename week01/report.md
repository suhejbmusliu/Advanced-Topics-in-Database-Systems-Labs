# Practice 1 Report · Inside the WAL

**CE 502 · Week 1** · Name: Suhejb Musliu · Student ID: 1003642 · Date: 2026-12-10

> Environment: course container `ce502/postgres:16` (PostgreSQL 16.10), Docker Desktop on Windows 11.
> The full raw output of every step is in [`outputs/`](outputs/). The terminal output is pasted below as text instead of screenshots.

---

## 1. WAL size vs table size (steps 1–3) · 3 points

I did steps 1–3 by hand first ([`outputs/01_steps1-3_by_hand.txt`](outputs/01_steps1-3_by_hand.txt)) and then ran the check script `01_measure_wal.sql` ([`outputs/01_measure_wal.txt`](outputs/01_measure_wal.txt)). The table below uses the check script, because it starts from a CHECKPOINT and so gives a clean measurement. Both runs gave the same sizes (16 MB WAL, 6672 kB table, 2208 kB index).

| Measurement | Your value |
|---|---|
| LSN before the insert | `0/2FFAC70` |
| LSN after the insert | `0/3F7B5B8` |
| WAL generated | 16 MB (16,255,304 bytes) |
| Table size (`pg_relation_size`) | 6672 kB |
| Index size (`pg_indexes_size`) | 2208 kB |
| Ratio WAL / (table + index) | **1.79** |

```
WAL position before the insert: 0/2FFAC70
INSERT 0 100000
WAL position after the insert:  0/3F7B5B8
 wal_generated | table_size | index_size | wal_to_data_ratio
---------------+------------+------------+-------------------
 16 MB         | 6672 kB    | 2208 kB    |              1.79
```

Inserting 100,000 rows wrote 16 MB of log, which is 1.79 times the size of the table and its primary-key index together. To see where the bytes went, I ran `pg_waldump --stats` on the WAL file that holds the insert ([`outputs/05_wal_stats.txt`](outputs/05_wal_stats.txt)). It contains 99,875 **Heap** records (9.2 MB, 58 %) and 100,144 **Btree** records (6.6 MB, 41 %). So almost every row produced two log records, one for the table and one for the index, which makes **index records** the second-biggest cost. Each record also carries a **record header** (transaction ID, LSN of the previous record, resource manager, CRC-32C checksum and block reference). These headers are 24+ bytes on top of a row that is only about 40 bytes of user data, so the per-row overhead is large for narrow rows like ours. **Full-page images** played only a small part here: 156 kB (1 %), because the script ran a CHECKPOINT just before an insert into a freshly truncated, empty table, so almost no existing page was modified for the first time. In a workload that updates many existing pages after each checkpoint, FPIs would be a much larger share. The DBMS accepts this cost because of the **write-ahead rule**: a changed page may only reach the data file after the log records that describe the change are safely on disk. In return, COMMIT only needs one sequential flush of the log instead of random writes of every data page. After a crash, **recovery** can redo every committed change from the log and ignore uncommitted ones, so the data files never have to be consistent on disk.

## 2. Your transaction in the log (step 4a) · 2 points

`02_my_transaction.sql` printed transaction ID **753** in WAL file `000000010000000000000003`. Output of `03_waldump.sh 000000010000000000000003 753` ([`outputs/03_waldump.txt`](outputs/03_waldump.txt)):

```
rmgr: Heap        len (rec/tot):  54/  54, tx: 753, lsn: 0/03F9D840, prev 0/03F9D7B0, desc: LOCK xmax: 753, off: 1, infobits: [LOCK_ONLY, EXCL_LOCK], ... blk 0
rmgr: Heap        len (rec/tot):  80/  80, tx: 753, lsn: 0/03F9D878, prev 0/03F9D840, desc: UPDATE old_xmax: 753, old_off: 1, ... new_off: 41, blkref #0: rel 1663/16384/16427 blk 833, blkref #1: ... blk 0
rmgr: Btree       len (rec/tot):  64/  64, tx: 753, lsn: 0/03F9D8C8, prev 0/03F9D878, desc: INSERT_LEAF off: 3, blkref #0: rel 1663/16384/16429 blk 1
rmgr: Transaction len (rec/tot):  34/  34, tx: 753, lsn: 0/03F9D908, prev 0/03F9D8C8, desc: COMMIT 2026-12-10 20:43:45.344118 UTC
```

| Record | rmgr | What it describes (in my words) |
|---|---|---|
| 1 | Heap | `LOCK`: transaction 753 puts an exclusive row lock on the old version of row `id = 1` (offset 1 on page 0) by writing its xid into `xmax`. |
| 2 | Heap | `UPDATE`: the new row version (`v = 'x'`) is written to page **833**, slot 41, and the old version on page 0 is marked as replaced. Two block references, because two pages change. |
| 3 | Btree | `INSERT_LEAF`: a new index entry in the primary-key index (relation 16429, leaf page 1) that points to the new row version on page 833. The key did not change, but its physical address did. |
| 4 | Transaction | `COMMIT` with its timestamp: the transaction is now committed. |

The **COMMIT record** makes the transaction durable. PostgreSQL only reports success after the log has been flushed up to and including this record. It is written last because it may only claim "everything is done" once all the change records before it are in the log. If the server crashes before the COMMIT record is on disk, recovery finds the changes without a commit and treats the transaction as never having happened.

## 3. A full-page image after CHECKPOINT (step 4b) · 2 points

Output of `04_checkpoint_fpw.sql` and `04_waldump_range.sh 0/3FAE0B8 0/3FB01C8` ([`outputs/04_checkpoint_fpw.txt`](outputs/04_checkpoint_fpw.txt), [`outputs/04_waldump_range.txt`](outputs/04_waldump_range.txt)):

```
 bytes_first_update_after_checkpoint | bytes_second_update_same_page | row2_location | row3_location
-------------------------------------+-------------------------------+---------------+---------------
                                8288 |                           176 | (0,121)       | (0,122)

rmgr: Heap        len (rec/tot): 65/ 8221, tx: 754, lsn: 0/03FAE0B8, ... desc: HOT_UPDATE old_off: 2, ... new_off: 121, blkref #0: rel 1663/16384/16427 blk 0 FPW
rmgr: Transaction len (rec/tot): 34/   34, tx: 754, lsn: 0/03FB00F0, ... desc: COMMIT 2026-12-10 20:43:51.354304 UTC
rmgr: Heap2       len (rec/tot): 59/   59, tx:   0, lsn: 0/03FB0118, ... desc: PRUNE ... redirected: [2->121] ... blk 0
rmgr: Heap        len (rec/tot): 70/   70, tx: 755, lsn: 0/03FB0158, ... desc: HOT_UPDATE old_off: 3, ... new_off: 122, blkref #0: rel 1663/16384/16427 blk 0
rmgr: Transaction len (rec/tot): 34/   34, tx: 755, lsn: 0/03FB01A0, ... desc: COMMIT 2026-12-10 20:43:51.358102 UTC
```

| | Bytes of WAL |
|---|---|
| First update after the checkpoint | **8,288** (the record itself is 65 bytes, 8,221 with the page image) |
| Second update, same page | **176** (a 70-byte record, plus a commit and a prune record) |

Both updates changed rows on the same page (`blk 0`, rows end up at `(0,121)` and `(0,122)`). The first one is the first change to that page since the **checkpoint**, so PostgreSQL attached a **full-page image** (marked `FPW`): a copy of the whole 8 kB page, which is why the record is 8,221 bytes instead of 65. The reason is the **torn page** problem. The database writes 8 kB pages, but the disk and OS may only guarantee atomic writes of 512 B or 4 kB. If the power fails in the middle of writing the page, the file holds half old and half new data, and a small "change slot 2" record cannot be applied to a corrupt page. Recovery always starts at the last checkpoint. With a full-page image in the log after that checkpoint, redo first restores a clean copy of the page and then applies the later small records to it. The second update touched a page that already has an image in the log since the checkpoint, so only the 70-byte change itself had to be logged. The FPW was there because `full_page_writes = on`, as the script's first output line shows.

## 4. ROLLBACK left no changes (steps 5–6) · 1 point

Done by hand ([`outputs/05_steps5-6_by_hand.txt`](outputs/05_steps5-6_by_hand.txt)) and checked with `05_rollback.sql` ([`outputs/05_rollback.txt`](outputs/05_rollback.txt)):

```
--- Before ---
 stock_qty | customer_balance | orders
        20 |           100.00 |      0
--- Inside the transaction, after two successful updates ---
 stock_qty | customer_balance
        19 |            75.00
ERROR:  null value in column "customer_id" of relation "orders" violates not-null constraint
DETAIL:  Failing row contains (1, null, null, null).
ERROR:  current transaction is aborted, commands ignored until end of transaction block
ROLLBACK
--- After ROLLBACK ---
 stock_qty | customer_balance | orders
        20 |           100.00 |      0
```

Inside the transaction the session already sees its own changes (19 and 75.00). After the failed INSERT the whole transaction is aborted, and after ROLLBACK the stock, the balance and the order count are exactly as before. The order was an **atomic** unit of work: all three steps or none.

## 5. What recovery does after a crash before ROLLBACK · 2 points

To see what the log holds for such a transaction, I ran the same failing order once more and dumped its records ([`outputs/07_rollback_in_wal.txt`](outputs/07_rollback_in_wal.txt)). Transaction 770 wrote two `HOT_UPDATE` records (stock and customer) and then an **`ABORT`** record, and no COMMIT record. In a crash before ROLLBACK, even the ABORT record would be missing.

At restart, PostgreSQL reads the control file, finds the last **checkpoint**, and replays the log from that checkpoint's redo point (the **redo** phase). It reapplies every logged change, including the two UPDATEs of our order, so the pages reach exactly the state they had at the crash. A data page that was already written to disk is no problem: redo compares the page LSN with the record LSN and skips changes that are already on the page. When the log ends, recovery has seen no **COMMIT record** for the order's transaction ID, so the transaction is treated as **not committed**, which is the same as aborted. A textbook ARIES system would now run an **undo** phase and write the before-images back. PostgreSQL does not need to, because of MVCC: the new row versions (stock 19, balance 75.00) carry the aborted transaction's ID in their `xmin`. The commit log (pg_xact) marks that ID as aborted, so every later reader treats those versions as invisible and keeps seeing the old ones (20 and 100.00). VACUUM removes the dead versions later. The result is **atomicity**: the partial order disappears completely, although one of its pages was already on disk. This is possible only because the **log** was written before the data page (write-ahead rule), so recovery knows which transaction changed the page and that this transaction never committed.

---

### Optional: extension results (not marked)

**Autocommit vs SAVEPOINT** ([`outputs/06_autocommit_savepoint.txt`](outputs/06_autocommit_savepoint.txt)):

```
===== 1. Autocommit =====             stock_qty 19 | customer_balance 75.00 | orders 0
===== 2. SAVEPOINT  =====             stock_qty 19 | customer_balance 75.00 | orders 1
```

Without BEGIN each statement commits on its own, so the customer paid and the stock went down, but no order exists. This is the inconsistency a transaction prevents. With `ROLLBACK TO SAVEPOINT` only the failed INSERT was undone, the corrected INSERT followed, and all three changes committed together.

**Cost of a COMMIT** (`commit_cost.py`, [`outputs/08_commit_cost.txt`](outputs/08_commit_cost.txt)):

```
Method                                             time            speed           log
1. COMMIT after every row                      13.241 s        151 rows/s      348.7 kB WAL
2. one transaction, one COMMIT                  2.284 s        876 rows/s      270.3 kB WAL
3. COMMIT every row, synchronous_commit=off     5.938 s        337 rows/s      343.8 kB WAL
```

One big transaction was 5.8× faster than committing every row. Under the write-ahead rule each COMMIT has to wait for an `fsync` of the log, so method 1 pays for 2,000 flushes and method 2 for one. Method 1 also writes about 78 kB more WAL: 2,000 extra COMMIT records, plus more partly filled WAL pages flushed one by one. The absolute times are high on this machine because every statement crosses the Docker Desktop network layer, but the ratio is what matters. With `synchronous_commit=off` (method 3), COMMIT returns before the log flush, so a crash can lose the last few hundred milliseconds of commits that were already reported as successful. The database stays consistent, but the most recent transactions are gone. I would accept that for re-creatable data such as a nightly bulk load, logs or sensor readings. I would not accept it for a bank transfer, which needs the default (method 1 or 2 with synchronous commit).

### Declaration

I did this practice myself. Any help (classmates, AI tools, websites) is listed here: I used Claude AI to learn how the WAL and pg_waldump work and to help me run the commands and write up the results.
