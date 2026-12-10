"""CE 502 · Practice 6 · Part A tests: they reproduce the numbers of Lessons 6-1 to 6-3.

Run from labs/week06/python:
    python -m pytest -q test_bea.py          # tests YOUR bea_starter.py -> "8 passed"
Every test fails until you implement the matching function; a failure prints the expected
and the actual value.
"""
import importlib
import os

# Students: leave this alone. It tests bea_starter.py. (The instructor can test the reference
# implementation with:  BEA_MODULE=bea python -m pytest -q test_bea.py)
bea = importlib.import_module(os.environ.get("BEA_MODULE", "bea_starter"))

L = bea.LECTURE
AA_EXPECTED = [[45, 0, 45, 0], [0, 80, 5, 75], [45, 5, 53, 3], [0, 75, 3, 78]]


def test_affinity_matrix():
    assert bea.affinity_matrix(L["attributes"], L["usage"], L["freq"]) == AA_EXPECTED


def test_bonds():
    aa = AA_EXPECTED
    assert bea.bond(aa, 0, 2) == 4410      # bond(A1, A3)
    assert bea.bond(aa, 2, 1) == 890       # bond(A3, A2)
    assert bea.bond(aa, 0, 1) == 225       # bond(A1, A2)
    assert bea.bond(aa, None, 2) == 0      # empty boundary column


def test_placing_a3():
    aa = AA_EXPECTED
    assert bea.cont(aa, None, 2, 0) == 8820     # A0 A3 A1
    assert bea.cont(aa, 0, 2, 1) == 10150       # A1 A3 A2
    assert bea.cont(aa, 1, 2, None) == 1780     # A2 A3 A5


def test_placing_a4():
    aa = AA_EXPECTED
    assert bea.cont(aa, None, 3, 0) == 270
    assert bea.cont(aa, 0, 3, 2) == -7014
    assert bea.cont(aa, 2, 3, 1) == 23486
    assert bea.cont(aa, 1, 3, None) == 23730


def test_order():
    order, _ = bea.bea(AA_EXPECTED)
    assert [L["attributes"][i] for i in order] == ["A1", "A3", "A2", "A4"]


def test_split_scores():
    zs = [r[5] for r in bea.split_scores(["A1", "A3", "A2", "A4"], L["usage"], L["freq"])]
    assert zs == [-2025, 3311, -6084]


def test_best_split():
    z, _, (ta, ba, *_rest) = bea.best_split(["A1", "A3", "A2", "A4"], L["usage"], L["freq"])
    assert z == 3311 and list(ta) == ["A1", "A3"] and list(ba) == ["A2", "A4"]


def test_rotation_finds_middle_cluster():
    # Start from an order where the {A1, A3} cluster sits in the middle: no plain cut finds it.
    z, rotation, (ta, ba, *_rest) = bea.best_split(["A2", "A1", "A3", "A4"], L["usage"], L["freq"], rotate=True)
    assert z == 3311
    assert {frozenset(ta), frozenset(ba)} == {frozenset({"A1", "A3"}), frozenset({"A2", "A4"})}
