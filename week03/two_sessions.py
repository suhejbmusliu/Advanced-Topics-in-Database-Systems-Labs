"""CE 502 · Practice 3 · Part A driver: two real sessions, one step at a time.

Runs the statements of sql/eN_*/session_a.sql and session_b.sql in their step order, on two separate
connections (session A and session B), and prints a psql-like transcript with the step number,
the session, the statement and its result or full error (message, DETAIL, SQLSTATE).
A statement that blocks on a lock is shown as "... waiting" and its result appears when it finishes.

Usage:  python two_sessions.py            (PGDSN defaults to postgresql://postgres:lab@localhost:5432/lab)
"""
import os
import sys
import threading
import time

import psycopg

DSN = os.environ.get("PGDSN", "postgresql://postgres:lab@localhost:5432/lab")
LOCK = threading.Lock()


def say(text=""):
    with LOCK:
        print(text, flush=True)


def reset(extra=None):
    with psycopg.connect(DSN, autocommit=True) as c:
        c.execute("DROP TABLE IF EXISTS acc")
        c.execute("CREATE TABLE acc (id int PRIMARY KEY, bal int NOT NULL)")
        c.execute("INSERT INTO acc VALUES (1, 100), (2, 100)")
        if extra:
            c.execute(extra)


def table():
    with psycopg.connect(DSN, autocommit=True) as c:
        return c.execute("SELECT id, bal FROM acc ORDER BY id").fetchall()


class Session:
    def __init__(self, name):
        self.name = name
        self.conn = psycopg.connect(DSN, autocommit=True)  # BEGIN/COMMIT sent explicitly, like psql
        self.pid = self.conn.execute("SELECT pg_backend_pid()").fetchone()[0]
        self.thread = None

    def run(self, step, sql):
        if self.thread:
            self.thread.join()

        def work():
            try:
                cur = self.conn.execute(sql)
                out = cur.fetchall() if cur.description else cur.statusmessage
                say(f"  [{self.name}] step {step}: {sql}\n        -> {out}")
            except psycopg.Error as e:
                d = e.diag
                msg = f"ERROR:  {d.message_primary}"
                if d.message_detail:
                    msg += f"\n        DETAIL: {d.message_detail}"
                if d.message_hint:
                    msg += f"\n        HINT:   {d.message_hint}"
                if d.context:
                    msg += f"\n        CONTEXT: {d.context.strip()}"
                msg += f"\n        SQLSTATE: {d.sqlstate}"
                say(f"  [{self.name}] step {step}: {sql}\n        -> {msg}")

        self.thread = threading.Thread(target=work)
        self.thread.start()
        self.thread.join(timeout=0.4)
        if self.thread.is_alive():
            say(f"  [{self.name}] step {step}: {sql}\n        -> ... waiting (blocked by a lock)")

    def close(self):
        if self.thread:
            self.thread.join()
        self.conn.close()


def experiment(title, steps, level=None, setup_extra=None):
    say(f"\n=== {title}" + (f" [{level}]" if level else " [READ COMMITTED, the default]") + " ===")
    reset(setup_extra)
    say(f"  start: {table()}")
    a, b = Session("A"), Session("B")
    say(f"  session A = backend pid {a.pid}, session B = backend pid {b.pid}")
    for step, who, sql in steps:
        (a if who == "A" else b).run(step, sql.replace("{LEVEL}", level or ""))
        time.sleep(0.3)
    time.sleep(1.5)  # deadlock_timeout = 1 s
    a.close(); b.close()
    say(f"  final: {table()}")


E1 = [(1, "A", "BEGIN"), (1, "B", "BEGIN"),
      (2, "A", "UPDATE acc SET bal = bal - 10 WHERE id = 1"),
      (3, "B", "UPDATE acc SET bal = bal - 10 WHERE id = 2"),
      (4, "A", "UPDATE acc SET bal = bal + 10 WHERE id = 2"),
      (5, "B", "UPDATE acc SET bal = bal + 10 WHERE id = 1")]
E1_END = [(6, "A", "ROLLBACK"), (6, "B", "COMMIT")]

E2 = [(1, "A", "BEGIN ISOLATION LEVEL {LEVEL}"),
      (2, "A", "SELECT bal FROM acc WHERE id = 1"),
      (3, "B", "UPDATE acc SET bal = 500 WHERE id = 1"),
      (4, "A", "SELECT bal FROM acc WHERE id = 1"),
      (5, "A", "COMMIT")]

E3 = [(1, "A", "BEGIN ISOLATION LEVEL {LEVEL}"), (1, "B", "BEGIN ISOLATION LEVEL {LEVEL}"),
      (2, "A", "SELECT bal FROM acc WHERE id = 1"),
      (3, "B", "SELECT bal FROM acc WHERE id = 1"),
      (4, "A", "UPDATE acc SET bal = 150 WHERE id = 1"),
      (5, "A", "COMMIT"),
      (6, "B", "UPDATE acc SET bal = 150 WHERE id = 1"),
      (7, "B", "COMMIT"),
      (8, "A", "SELECT bal FROM acc WHERE id = 1")]

E3_FIX_ATOMIC = [(1, "A", "BEGIN"), (1, "B", "BEGIN"),
                 (4, "A", "UPDATE acc SET bal = bal + 50 WHERE id = 1"),
                 (6, "B", "UPDATE acc SET bal = bal + 50 WHERE id = 1"),
                 (5, "A", "COMMIT"),
                 (7, "B", "COMMIT"),
                 (8, "A", "SELECT bal FROM acc WHERE id = 1")]

E3_FIX_FOR_UPDATE = [(1, "A", "BEGIN"), (1, "B", "BEGIN"),
                     (2, "A", "SELECT bal FROM acc WHERE id = 1 FOR UPDATE"),
                     (3, "B", "SELECT bal FROM acc WHERE id = 1 FOR UPDATE"),
                     (4, "A", "UPDATE acc SET bal = 150 WHERE id = 1"),
                     (5, "A", "COMMIT"),
                     (6, "B", "UPDATE acc SET bal = 200 WHERE id = 1   -- B read 150, writes 150 + 50"),
                     (7, "B", "COMMIT"),
                     (8, "A", "SELECT bal FROM acc WHERE id = 1")]

E4 = [(1, "A", "BEGIN ISOLATION LEVEL {LEVEL}"),
      (2, "A", "SELECT count(*) FROM acc WHERE bal >= 100"),
      (3, "B", "INSERT INTO acc VALUES (3, 300)"),
      (4, "A", "SELECT count(*) FROM acc WHERE bal >= 100"),
      (5, "A", "COMMIT")]

E5 = [(1, "A", "BEGIN ISOLATION LEVEL {LEVEL}"), (1, "B", "BEGIN ISOLATION LEVEL {LEVEL}"),
      (2, "A", "SELECT sum(bal) FROM acc"),
      (3, "B", "SELECT sum(bal) FROM acc"),
      (4, "A", "UPDATE acc SET bal = 0 WHERE id = 1"),
      (5, "B", "UPDATE acc SET bal = 0 WHERE id = 2"),
      (6, "A", "COMMIT"),
      (7, "B", "COMMIT")]

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "e1"):
        experiment("E1 Deadlock", E1 + E1_END)
    if which in ("all", "e2"):
        for lvl in ("READ COMMITTED", "REPEATABLE READ"):
            experiment("E2 Non-repeatable read", E2, lvl)
    if which in ("all", "e3"):
        for lvl in ("READ COMMITTED", "REPEATABLE READ"):
            experiment("E3 Lost update (the app computes 100 + 50)", E3, lvl)
        experiment("E3 fix 1: atomic UPDATE bal = bal + 50", E3_FIX_ATOMIC)
        experiment("E3 fix 2: SELECT ... FOR UPDATE", E3_FIX_FOR_UPDATE)
    if which in ("all", "e4"):
        for lvl in ("READ COMMITTED", "REPEATABLE READ"):
            experiment("E4 Phantom", E4, lvl)
    if which in ("all", "e5"):
        for lvl in ("READ COMMITTED", "REPEATABLE READ", "SERIALIZABLE"):
            experiment("E5 Write skew (extension)", E5, lvl)
