"""CE 502 · Practice 6 · Part B: STUDENT, from BEA order to two cuts and an allocation.

Uses the functions implemented in bea_starter.py.  Run from labs/week06/python:
    python part_b.py
"""
from bea_starter import (EXERCISE2, affinity_matrix, bea, best_split, print_splits,
                         queries_inside, split_scores)

D = EXERCISE2
names, usage, freq, sites, cols = D["attributes"], D["usage"], D["freq"], D["sites"], D["columns"]


def show(block):
    return "{" + ", ".join(f"{a} {cols[a]}" for a in block) + "}"


aa = affinity_matrix(names, usage, freq)
order, _ = bea(aa, names=names)
order_names = [names[i] for i in order]
print("BEA order:", " ".join(order_names), "=", ", ".join(cols[a] for a in order_names))

# ---- First cut ---------------------------------------------------------------
z1, _, (ta, ba, *_r) = best_split(order_names, usage, freq)
print(f"\nFirst cut: {show(ta)} | {show(ba)}  (z = {z1:,})")
zr, rr, (tar, bar, *_r) = best_split(order_names, usage, freq, rotate=True)
print(f"First cut with rotation: {show(tar)} | {show(bar)}  (z = {zr:,}, rotation {rr})")

# ---- Second cut: the larger block, only the queries that lie inside it ---------------
big, small = (ta, ba) if len(ta) >= len(ba) else (ba, ta)
usage2 = queries_inside(usage, big)
freq2 = {q: freq[q] for q in usage2}
print(f"\nSecond cut inside the larger block {show(big)}")
print("Queries that lie inside it:", ", ".join(f"{q} ({'+'.join(map(str, freq2[q]))} = {sum(freq2[q])})"
                                               for q in usage2))
print_splits(big, usage2, freq2)
z2, _, (ta2, ba2, *_r) = best_split(big, usage2, freq2)
print(f"Best second cut: {show(ta2)} | {show(ba2)}  (z = {z2:,})"
      + ("  -> z > 0: cut again" if z2 > 0 else "  -> z <= 0: do not cut"))
zr2, rr2, (tar2, bar2, *_r) = best_split(big, usage2, freq2, rotate=True)
print(f"Best second cut with rotation: {show(tar2)} | {show(bar2)}  (z = {zr2:,}, rotation {rr2})")

fragments = [small, ta2, ba2] if z2 > 0 else [small, big]
fragments = sorted(fragments, key=lambda f: names.index(f[0]))

# ---- Allocation ----------------------------------------------------------------
print("\nAllocation: per site, the accesses of the queries a fragment answers ON ITS OWN")
alone_all = set()
for i, frag in enumerate(fragments, 1):
    alone = [q for q, used in usage.items() if set(used) <= set(frag)]
    alone_all |= set(alone)
    per_site = [sum(freq[q][s] for q in alone) for s in range(len(sites))]
    best = max(range(len(sites)), key=lambda s: per_site[s])
    print(f"  F{i} {show(frag)} + sid: answers {', '.join(alone) or '-'};  "
          + " / ".join(f"{sites[s]} {per_site[s]}" for s in range(len(sites)))
          + f"  -> {sites[best]}")

print("\nQueries that still need a join of two or more fragments:")
total = 0
for q, used in usage.items():
    if q not in alone_all:
        needed = [f"F{i}" for i, frag in enumerate(fragments, 1) if set(used) & set(frag)]
        print(f"  {q} uses {', '.join(cols[a] for a in used)}: needs {' ⋈ '.join(needed)}, "
              f"{sum(freq[q])} accesses per hour ({' / '.join(f'{sites[s]} {freq[q][s]}' for s in range(len(sites)))})")
        total += sum(freq[q])
print(f"  total: {total} of {sum(sum(f) for f in freq.values())} accesses per hour need a join")
