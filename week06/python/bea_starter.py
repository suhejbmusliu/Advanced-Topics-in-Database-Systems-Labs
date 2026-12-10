"""CE 502 · Practice 6 · Part A starter: implement vertical fragmentation with the Bond Energy Algorithm.

Fill in the six TODOs, in this order: affinity_matrix, bond, cont, bea, split_scores, best_split.
Each docstring says exactly what to compute. The data and the report code are complete.

Check your work (from labs/week06/python):
    python -m pytest -q test_bea.py      # 8 tests with the lecture numbers -> "8 passed"
    python bea_starter.py                # lecture trace: 10,150 · 23,730 · z = 3,311
    python bea_starter.py exercise2      # Part B: the STUDENT data
Tie rule in bea(): if two positions give the same cont(), keep the LEFTMOST one.
"""
from __future__ import annotations

import sys

# ---------------------------------------------------------------------------
# Data sets
# ---------------------------------------------------------------------------

# Lecture example. usage[q] = attributes used by query q; freq[q] = accesses per hour at S1, S2, S3.
LECTURE = {
    "attributes": ["A1", "A2", "A3", "A4"],
    "sites": ["S1", "S2", "S3"],
    "usage": {"Q1": ["A1", "A3"], "Q2": ["A2", "A3"], "Q3": ["A2", "A4"], "Q4": ["A3", "A4"]},
    "freq": {"Q1": [15, 20, 10], "Q2": [5, 0, 0], "Q3": [25, 25, 25], "Q4": [3, 0, 0]},
}

# Part B: STUDENT(sid, name, email, gpa, credits, tuition, balance). The key sid is left out;
# BEA works on the non-key attributes A1 name, A2 email, A3 gpa, A4 credits, A5 tuition, A6 balance.
EXERCISE2 = {
    "attributes": ["A1", "A2", "A3", "A4", "A5", "A6"],
    "columns": {"A1": "name", "A2": "email", "A3": "gpa", "A4": "credits", "A5": "tuition", "A6": "balance"},
    "sites": ["Registry", "Finance", "Web portal"],
    "usage": {
        "Q1": ["A1", "A2"],             # directory lookup
        "Q2": ["A3", "A4"],             # academic standing
        "Q3": ["A5", "A6"],             # billing
        "Q4": ["A1", "A3", "A4"],       # transcript header
        "Q5": ["A1", "A5", "A6"],       # invoice
        "Q6": ["A2", "A6"],             # payment reminder e-mail
    },
    "freq": {"Q1": [10, 5, 60], "Q2": [40, 0, 10], "Q3": [0, 50, 5],
             "Q4": [25, 0, 5], "Q5": [0, 30, 0], "Q6": [0, 8, 2]},
}


# ---------------------------------------------------------------------------
# The six functions you implement
# ---------------------------------------------------------------------------

def affinity_matrix(attributes, usage, freq):
    """Return the n x n matrix aa (a list of lists) where aa[i][j] is the sum of the TOTAL
    frequencies (all sites added up) of the queries that use BOTH attributes[i] and attributes[j].
    The diagonal aa[i][i] is the total frequency of the queries that use attributes[i].
    Lecture example: the row for A2 is [0, 80, 5, 75]."""
    total = {q: sum(f) for q, f in freq.items()}          # all sites added up
    used = {q: set(a) for q, a in usage.items()}
    return [[sum(total[q] for q in usage if ai in used[q] and aj in used[q])
             for aj in attributes]
            for ai in attributes]


def bond(aa, x, y):
    """bond(Ax, Ay) = sum over every row z of aa[z][x] * aa[z][y].
    x or y may be None (the empty column A0 or A(n+1) at either end of the matrix): then return 0.
    Lecture example: bond(aa, 0, 2) == 4410."""
    if x is None or y is None:
        return 0
    return sum(row[x] * row[y] for row in aa)


def cont(aa, i, k, j):
    """Contribution of placing column k between columns i and j (i or j may be None):
    2*bond(i, k) + 2*bond(k, j) - 2*bond(i, j).
    Lecture example: cont(aa, 0, 2, 1) == 10150."""
    return 2 * bond(aa, i, k) + 2 * bond(aa, k, j) - 2 * bond(aa, i, j)


def bea(aa, verbose=False, names=None):
    """Bond energy algorithm. Return (order, trace).
    - order starts as [0, 1] (the first two columns).
    - For each next column k = 2 .. n-1, try every position: before the first column,
      between each neighbouring pair, and after the last. The left/right neighbour of an end
      position is None.
    - Insert k at the position with the largest cont(); on a TIE keep the FIRST (leftmost) one.
    - trace: one list per placed column, of (left_name, k_name, right_name, value) tuples,
      using "A0" and f"A{n+1}" for the empty end columns.
    - If verbose, print every try and the new order (format it like the reference output).
    names defaults to ["A1", "A2", ...]. Lecture example: order [0, 2, 1, 3] = A1 A3 A2 A4."""
    n = len(aa)
    names = names or [f"A{i + 1}" for i in range(n)]

    def name(idx, end):
        return names[idx] if idx is not None else end

    order = [0, 1][:n]
    trace = []
    for k in range(2, n):
        tries, best_pos, best_val = [], None, None
        for pos in range(len(order) + 1):                  # before first .. after last
            left = order[pos - 1] if pos > 0 else None
            right = order[pos] if pos < len(order) else None
            val = cont(aa, left, k, right)
            tries.append((name(left, "A0"), names[k], name(right, f"A{n + 1}"), val))
            if best_val is None or val > best_val:          # '>' keeps the LEFTMOST slot on a tie
                best_pos, best_val = pos, val
        order.insert(best_pos, k)
        trace.append(tries)
        if verbose:
            print(f"Place {names[k]}:")
            for l, m, r, v in tries:
                print(f"   cont({l}, {m}, {r}) = {v:>9,}")
            print(f"   -> order {' '.join(names[i] for i in order)}")
    return order, trace


def split_scores(order_names, usage, freq):
    """For every single cut of order_names into TA = order_names[:cut] (top, left) and
    BA = order_names[cut:] (bottom, right), cut = 1 .. n-1, return a list of
      (TA, BA, CTQ, CBQ, COQ, z) with
      CTQ = total frequency of the queries that use ONLY attributes in TA
      CBQ = total frequency of the queries that use ONLY attributes in BA
      COQ = total frequency of all other queries (they need both fragments)
      z   = CTQ * CBQ - COQ ** 2
    TA and BA are lists. Lecture example on A1 A3 A2 A4: z values -2025, 3311, -6084."""
    results = []
    for cut in range(1, len(order_names)):
        ta, ba = list(order_names[:cut]), list(order_names[cut:])
        top, bottom = set(ta), set(ba)
        ctq = cbq = coq = 0
        for q, used in usage.items():
            f = sum(freq[q])
            if set(used) <= top:
                ctq += f
            elif set(used) <= bottom:
                cbq += f
            else:
                coq += f
        results.append((ta, ba, ctq, cbq, coq, ctq * cbq - coq ** 2))
    return results


def best_split(order_names, usage, freq, rotate=False):
    """Return (z, rotation, result) for the cut with the largest z, where result is the tuple from
    split_scores; on a tie keep the first one found.
    rotate=False: rotation is 0 and only order_names itself is tried.
    rotate=True: also try every rotation r = 1 .. n-1, i.e. order_names[r:] + order_names[:r]
    (moves the first column to the end, repeatedly). This finds a cluster in the middle of the order."""
    rotations = range(len(order_names)) if rotate else [0]
    best = None
    for r in rotations:
        rotated = list(order_names[r:]) + list(order_names[:r])
        for result in split_scores(rotated, usage, freq):
            if best is None or result[5] > best[0]:          # '>' keeps the first one on a tie
                best = (result[5], r, result)
    return best


# ---------------------------------------------------------------------------
# Helpers and report
# ---------------------------------------------------------------------------

def clustered(aa, order):
    """Clustered affinity matrix: rows and columns permuted into BEA order."""
    return [[aa[i][j] for j in order] for i in order]


def global_am(aa, order):
    """AM = sum over cells of aff * (left neighbour + right neighbour) in the given column order."""
    ca, n = clustered(aa, order), len(order)
    return sum(ca[i][j] * ((ca[i][j - 1] if j > 0 else 0) + (ca[i][j + 1] if j < n - 1 else 0))
               for i in range(n) for j in range(n))


def queries_inside(usage, block):
    """Only the queries whose attributes all lie in the block (used for a second, recursive cut)."""
    return {q: used for q, used in usage.items() if set(used) <= set(block)}


def print_matrix(names, m):
    print("      " + "".join(f"{a:>7}" for a in names))
    for a, row in zip(names, m):
        print(f"{a:>6}" + "".join(f"{v:>7,}" for v in row))


def print_splits(order_names, usage, freq):
    for ta, ba, ctq, cbq, coq, z in split_scores(order_names, usage, freq):
        print(f"   {{{','.join(ta)}}} | {{{','.join(ba)}}}:  CTQ={ctq:>3} CBQ={cbq:>3} COQ={coq:>3}  z={z:>8,}")


def run(data, title):
    names, usage, freq = data["attributes"], data["usage"], data["freq"]
    print(f"===== {title} =====\n")
    if "columns" in data:
        print("Attributes: " + ", ".join(f"{a} {c}" for a, c in data["columns"].items()))
    print(f"Sites: {', '.join(data['sites'])}\n")
    print("Total access frequency per query:")
    for q, f in freq.items():
        print(f"   {q}: {' + '.join(map(str, f))} = {sum(f):>3}   uses {', '.join(usage[q])}")

    aa = affinity_matrix(names, usage, freq)
    print("\nAttribute affinity matrix AA:")
    print_matrix(names, aa)

    print("\nBond energy algorithm (start with the first two columns; ties: leftmost slot):")
    order, _ = bea(aa, verbose=True, names=names)
    order_names = [names[i] for i in order]
    print("\nClustered affinity matrix CA:")
    print_matrix(order_names, clustered(aa, order))
    print(f"\nGlobal affinity measure AM: original order {global_am(aa, list(range(len(names)))):,}"
          f"   BEA order {global_am(aa, order):,}")

    print("\nSplit points  z = CTQ*CBQ - COQ^2:")
    print_splits(order_names, usage, freq)
    z, _, (ta, ba, *_rest) = best_split(order_names, usage, freq)
    print(f"\nBest cut: {{{', '.join(ta)}}} | {{{', '.join(ba)}}}  (z = {z:,})")
    zr, rr, (tar, bar, *_r2) = best_split(order_names, usage, freq, rotate=True)
    print(f"Best cut with rotation: {{{', '.join(tar)}}} | {{{', '.join(bar)}}}  (z = {zr:,}, rotation {rr})")
    return aa, order_names, ta, ba


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "exercise2":
        run(EXERCISE2, "Part B: STUDENT (6 attributes, 6 queries, 3 sites)")
        print("\nNext (Part B): cut the larger block again, using only the queries that lie inside it.")
        print("Hint:  usage2 = queries_inside(EXERCISE2['usage'], block)")
        print("       freq2 = {q: EXERCISE2['freq'][q] for q in usage2}")
        print("       split_scores(block, usage2, freq2)")
    else:
        run(LECTURE, "Lecture example (4 attributes, 4 queries, 3 sites)")
