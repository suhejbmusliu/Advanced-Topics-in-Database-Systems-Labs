# Practice 3 Report · Race Yourself

**CE 502 · Week 3** · Name: Suhejb Musliu · Student ID: 1003642 · Date: 2026-12-10

> Environment: course container `ce502/postgres:16` (PostgreSQL 16.10). The two sessions A and B were two separate database connections. [`two_sessions.py`](two_sessions.py) sends the statements of `sql/eN_*/session_a.sql` and `session_b.sql` one step at a time, in step order, and the table is reset (`00_setup.sql`) before each run. The full transcript, with every step, is in [`outputs/partA_two_sessions.txt`](outputs/partA_two_sessions.txt).

---

## 1. E1 · Deadlock · 2 points

Transcript ([`outputs/partA_two_sessions.txt`](outputs/partA_two_sessions.txt); server log in [`outputs/partA_e1_server_log.txt`](outputs/partA_e1_server_log.txt)):

```
session A = backend pid 928, session B = backend pid 929
[A] step 2: UPDATE acc SET bal = bal - 10 WHERE id = 1   -> UPDATE 1
[B] step 3: UPDATE acc SET bal = bal - 10 WHERE id = 2   -> UPDATE 1
[A] step 4: UPDATE acc SET bal = bal + 10 WHERE id = 2   -> ... waiting (blocked by a lock)
(B sends step 5: UPDATE acc SET bal = bal + 10 WHERE id = 1, which closes the cycle; about 1 s later:)
[A] step 4: -> ERROR:  deadlock detected
        DETAIL: Process 928 waits for ShareLock on transaction 4854; blocked by process 929.
                Process 929 waits for ShareLock on transaction 4853; blocked by process 928.
        HINT:   See server log for query details.
        CONTEXT: while updating tuple (0,2) in relation "acc"
        SQLSTATE: 40P01
[B] step 5: -> UPDATE 1
[A] step 6: ROLLBACK
[B] step 6: COMMIT
final: [(1, 110), (2, 90)]

server log:  Process 928: UPDATE acc SET bal = bal + 10 WHERE id = 2
             Process 929: UPDATE acc SET bal = bal + 10 WHERE id = 1
```

| Question | Your answer |
|---|---|
| Which session was aborted? | **A** (pid 928, transaction 4853) |
| Final balances of rows 1 and 2 | row 1 = **110**, row 2 = **90** (only B's transfer of 10 from 2 to 1) |

**Wait-for graph at step 5:** `A (T4853) → B (T4854)` because A waits for row 2, which B locked at step 3, and `B (T4854) → A (T4853)` because B waits for row 1, which A locked at step 2. The graph has a **cycle**, so neither can ever proceed: this is a deadlock. PostgreSQL does not check for cycles immediately. A blocked backend waits `deadlock_timeout` (1 s), then searches the wait-for graph. A had been waiting longest, so A's check ran first, found the cycle, and **aborted A's own transaction** (SQLSTATE 40P01). Its row lock on row 1 was released, so B's waiting UPDATE got the lock and B could commit. The aborted transaction's first update (−10 on row 1) was rolled back as well, which is why only B's transfer is visible. The application rule that prevents this deadlock is to **always lock rows in a fixed global order**, for example by ascending `id`: every transfer updates the account with the smaller id first, whatever the direction of the money. Then both A and B ask for row 1 first, one simply waits for the other, and no cycle can form.

## 2. Anomaly table from your own runs · 3 points

| Experiment | Read Committed: what you saw | Anomaly? | Repeatable Read: what you saw | Anomaly? |
|---|---|---|---|---|
| E2 Non-repeatable read | first read = 100, **second read = 500** | **Yes** | first read = 100, **second read = 100** | No |
| E3 Lost update | **final balance = 150** (both apps wrote 100 + 50) | **Yes**, one +50 lost | B's UPDATE: **`ERROR: could not serialize access due to concurrent update` (40001)**, B's COMMIT → ROLLBACK; final 150 | No (B must retry) |
| E4 Phantom | count = **2 → 3** | **Yes** | count = **2 → 2** | No |

- **E2.** At Read Committed every *statement* takes a new snapshot, so A's second SELECT saw B's committed 500 (**statement snapshot**). At Repeatable Read the whole transaction reads from the snapshot taken at its first query, so A kept seeing 100 (**transaction snapshot**).
- **E3.** At Read Committed, B's `UPDATE … SET bal = 150` waited for no one (A had already committed) and simply overwrote A's 150 with its own stale 100 + 50. There was no error, so the lost update was silent. At Repeatable Read, B's snapshot was older than A's committed change to the same row. PostgreSQL refuses to write over a row version that B could not see and raises a **serialization failure** (40001) instead of losing the update. Both fixes worked at Read Committed (final balance **200** in both): `SET bal = bal + 50` takes a **row lock** and re-reads the latest row version, and `SELECT … FOR UPDATE` made B wait until A committed and then read 150.
- **E4.** At Read Committed, A's second count used a new statement snapshot that includes B's committed row (3, 300), so a **phantom** appeared. At Repeatable Read, the **transaction snapshot** from A's first query does not contain rows inserted later, so the count stayed 2.

## 3. E4 at Repeatable Read · 1 point

The SQL standard only says that Repeatable Read must prevent dirty and non-repeatable reads, and it *allows* phantoms. PostgreSQL showed none because it implements Repeatable Read as **snapshot isolation** with MVCC. The transaction sees exactly the rows committed before its snapshot was taken, and a row inserted later carries an `xmin` that is not visible to that snapshot, so new rows can never appear, whatever the predicate. Snapshot isolation is still **not serializable**: it allows **write skew**. My E5 run shows it. At Repeatable Read both sessions saw sum = 200, each emptied a *different* row, both commits succeeded, and the rule "at least one account keeps money" was broken (final `[(1, 0), (2, 0)]`). Only Serializable (SSI) detected the read/write dependency cycle and aborted B.

## 4. Part B · Lost update in Python · 2 points

```
naive       final balance =  302   expected = 500   lost updates = 198
for_update  final balance =  500   expected = 500   lost updates = 0
atomic      final balance =  500   expected = 500   lost updates = 0
```

| Mode | Final balance |
|---|---|
| naive | **302** (198 of 400 increments lost) |
| for_update | **500** |
| atomic | **500** |

`naive` loses updates without any error because each transaction is correct on its own and Read Committed allows the interleaving. No constraint is violated and no lock is held between the read and the write, so the DBMS sees nothing wrong. One lost increment looks like this:

```
T1: SELECT bal → 120
                                T2: SELECT bal → 120
T1: UPDATE acc SET bal = 121; COMMIT
                                T2: UPDATE acc SET bal = 121; COMMIT   ← overwrites T1, should be 122
```

T2 computed its new value from a read that was already stale when it wrote, so T1's +1 vanished. With `SELECT … FOR UPDATE` the read takes an **exclusive row lock**: T2's SELECT waits until T1 commits and then returns 121, so it writes 122. Read and write become one critical section, at the cost of the threads running one after the other on that row. With `UPDATE acc SET bal = bal + 1` the read and the write are a **single statement**. The DBMS locks the row, and if another transaction changed it meanwhile, Read Committed re-evaluates `bal + 1` on the newest committed version after the lock is granted. The arithmetic therefore always happens on the latest value. Both fixes reach 500 because no transaction can base a write on a value another transaction is about to change.

## 5. Handling `deadlock detected` and `could not serialize access` · 2 points

Both SQLSTATE `40P01` (deadlock) and `40001` (serialization failure) mean: *this transaction was aborted only because of a conflict with another one, and the same work will most likely succeed if tried again.* The application must therefore **roll back and repeat the whole transaction from `BEGIN`**, including all its reads. It must not repeat only the failing statement, because the values it read earlier may now be stale. The retry loop should run a **bounded number of times** (for example 5–10). It should wait a short **random, growing delay** between attempts (exponential backoff with jitter), so the two conflicting clients do not collide again at the same moment. After the last attempt it reports a real error to the user. Other errors (a constraint violation, a syntax error) must *not* be retried, because they will fail again. Since the transaction body may run several times, it must not contain **side effects outside the database**: no sending an e-mail, calling a payment API or writing to a message queue inside the transaction. Those happen once, after a successful COMMIT, or go through an outbox table that is committed with the transaction. Deadlocks should also be made rare in the first place by locking rows in a fixed order (section 1).

```python
RETRYABLE = (errors.SerializationFailure, errors.DeadlockDetected)   # 40001, 40P01
for attempt in range(1, MAX_TRIES + 1):
    try:
        with conn.transaction():                 # BEGIN ... COMMIT, ROLLBACK on exception
            bal = conn.execute("SELECT bal FROM acc WHERE id = 1").fetchone()[0]
            conn.execute("UPDATE acc SET bal = %s WHERE id = 1", (bal + 1,))
        break                                    # committed
    except RETRYABLE:
        if attempt == MAX_TRIES:
            raise                                # give up, report to the user
        time.sleep(random.uniform(0, min(0.5, 0.005 * 2 ** (attempt - 1))))
send_confirmation_email()                        # side effect only after COMMIT
```

`retry_demo.py` shows the effect at Repeatable Read ([`outputs/ext_retry_demo.txt`](outputs/ext_retry_demo.txt)): without retry, 100 of 300 increments were given up (final 200). With the loop above, 79 conflicts happened but every one was retried and the final value was exactly 300.

---

### Optional: extension results (not marked)

**E5 write skew** ([`outputs/partA_two_sessions.txt`](outputs/partA_two_sessions.txt)):

| Level | Result |
|---|---|
| Read Committed | both commits succeed, final `[(1, 0), (2, 0)]`, rule broken |
| Repeatable Read | both commits succeed, final `[(1, 0), (2, 0)]`, rule broken (snapshot isolation allows write skew) |
| Serializable | B's COMMIT: `ERROR: could not serialize access due to read/write dependencies among transactions`, `DETAIL: Reason code: Canceled on identification as a pivot, during commit attempt` (40001). Final `[(1, 0), (2, 100)]`, rule kept |

**retry_demo.py**:

```
no retry         final =  200 (expected 300)   40001/40P01 errors = 100   increments given up = 100
with retry loop  final =  300 (expected 300)   40001/40P01 errors =  79   increments given up = 0
```

**Self-check** (`run_experiments.py`, [`outputs/ext_run_experiments_selfcheck.txt`](outputs/ext_run_experiments_selfcheck.txt)): all final states equal my step-by-step runs (E1 110/90, E2 500, E3 150, E4 3 rows, E5 RR 0/0, E5 Serializable 0/100).

### Declaration

I did this practice myself. Any help (classmates, AI tools, websites) is listed here: I used Claude AI for learning the isolation levels and for help writing the two-session Python script and the report.
