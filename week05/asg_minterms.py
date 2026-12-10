"""CE 502 · Practice 5 · Exercise 2: minterms.py adapted to ASG (q1: dur >= 24, q2: resp = 'Manager').

Copy of labs/week05/python/minterms.py with ASG's rows, predicates and domain samples.
Run:  python asg_minterms.py            (pass  --q3  to add q3: dur >= 12)
"""
import sys
from itertools import product

# --- The relation (ASG from 01_schema.sql): (eno, pno, resp, dur) -------------
ASG = [
    ("E1", "P1", "Manager", 12),    ("E2", "P1", "Analyst", 24),
    ("E2", "P2", "Analyst", 6),     ("E3", "P3", "Consultant", 10),
    ("E3", "P4", "Engineer", 48),   ("E4", "P2", "Programmer", 18),
    ("E5", "P2", "Manager", 24),    ("E6", "P4", "Manager", 48),
    ("E7", "P3", "Engineer", 36),   ("E8", "P3", "Manager", 40),
    ("E1", "P6", "Engineer", 20),   ("E5", "P5", "Analyst", 15),
]

# --- Simple predicates --------------------------------------------------------
PREDICATES = {
    "q1: dur>=24":        lambda r: r[3] >= 24,
    "q2: resp='Manager'": lambda r: r[2] == "Manager",
}
if "--q3" in sys.argv:
    PREDICATES["q3: dur>=12"] = lambda r: r[3] >= 12

# --- Attribute domains, used to decide which minterms are contradictory --------
RESP_DOMAIN = ["Manager", "Analyst", "Engineer", "Programmer", "Consultant", "Tester"]
DUR_SAMPLES = [0, 11, 12, 23, 24, 100]                 # values on both sides of every cut


def satisfiable(signs):
    preds = list(PREDICATES.values())
    for resp in RESP_DOMAIN:
        for dur in DUR_SAMPLES:
            row = ("?", "?", resp, dur)
            if all(p(row) == s for p, s in zip(preds, signs)):
                return True
    return False


def label(signs):
    names = [n.split(": ")[1] for n in PREDICATES]
    return " ∧ ".join(n if s else f"¬({n})" for n, s in zip(names, signs))


def main():
    n = len(PREDICATES)
    all_minterms = list(product([True, False], repeat=n))
    print(f"{n} simple predicates -> {len(all_minterms)} minterms before elimination\n")
    valid = []
    for signs in all_minterms:
        ok = satisfiable(signs)
        print(f"  {'keep' if ok else 'drop'}  {label(signs)}")
        if ok:
            valid.append(signs)
    print(f"\n{len(valid)} minterms remain -> {len(valid)} fragments\n")
    preds = list(PREDICATES.values())
    for i, signs in enumerate(valid, 1):
        rows = [f"{r[0]}-{r[1]}" for r in ASG if all(p(r) == s for p, s in zip(preds, signs))]
        print(f"  m{i}: {label(signs):45s} rows: {', '.join(rows) or '(empty)'}")
    assigned = [(r[0], r[1]) for r in ASG for signs in valid
                if all(p(r) == s for p, s in zip(preds, signs))]
    print("\nCompleteness:", "OK" if sorted(set(assigned)) == sorted((r[0], r[1]) for r in ASG) else "FAIL")
    print("Disjointness:", "OK" if len(assigned) == len(set(assigned)) else "FAIL")


if __name__ == "__main__":
    main()
