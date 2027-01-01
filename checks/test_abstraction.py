"""Independent finite counterexamples for Abstraction 1 (offline only)."""

import sys
import unittest
from pathlib import Path
from itertools import chain, product

if __package__:
    from . import conformance as c
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import conformance as c

P, F, U = "pass", "fail", "unknown"
KEYS = ("task", "phase", "domain", "model", "epoch")


def token(x):
    return bool(c.matches("token", x))


def valid_basis(b):
    if type(b) is not dict or b.keys() != {*KEYS, "plans"} or not all(token(b[k]) for k in KEYS):
        return False
    plans = b["plans"]
    return (type(plans) is list and bool(plans) and all(map(token, plans))
            and len(set(plans)) == len(plans))


def evaluate(raw):
    try:
        x = c.load(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
    except (ValueError, RecursionError):
        return None
    if type(x) is not dict or x.keys() != {"abstraction", "basis", "current", "scope", "rows"}:
        return None
    b, now, scope, rows = x["basis"], x["current"], x["scope"], x["rows"]
    if x["abstraction"] != "1" or not valid_basis(b) or (now is not None and not valid_basis(now)):
        return None
    if scope not in (P, F, U) or type(rows) is not list or not rows:
        return None
    plans = b["plans"]
    by_key, projection = {}, {}
    for i, row in enumerate(rows):
        if type(row) is not list or len(row) != 3:
            return None
        seen, key, grades = row
        if not token(seen) or not token(key) or projection.setdefault(seen, key) != key:
            return None
        if type(grades) is not list or len(grades) != len(plans) or any(g not in (P, F, U) for g in grades):
            return None
        by_key.setdefault(key, {}).setdefault(seen, []).append(i)
    if now != b or scope != P:
        state = "stale" if now != b else ("outside" if scope == F else "unproved")
        return dict(state=state, groups=[])

    def grade(i, j):
        return rows[i][2][j]

    def accepted(indices):
        return [name for j, name in enumerate(plans) if all(grade(i, j) == P for i in indices)]

    def rejected(indices):
        return [next((i for i in indices if grade(i, j) == F), None) for j in range(len(plans))]

    groups = []
    for key, views in by_key.items():
        indices = sorted(chain.from_iterable(views.values()))
        common, against = accepted(indices), rejected(indices)
        kind = U
        if common:
            kind = "common"
        elif None not in against:
            for i in indices:
                if set(rows[i][2]) == {F}:
                    kind, against = "no_plan", [i] * len(plans)
                    break
            else:
                for view in views.values():
                    if all(P in rows[i][2] for i in view) and None not in rejected(view):
                        kind, against = "blind", rejected(view)
                        break
                else:
                    if all(accepted(view) for view in views.values()):
                        kind = "loss"
        groups.append(dict(key=key, count=len(indices), kind=kind, common=common, against=against))
    return dict(state="reviewed", groups=groups)


def packet(rows, plans=("A", "B"), task="deliver", epoch="e1"):
    basis = dict(task=task, phase="select", domain="line.1", model="m.1",
                 epoch=epoch, plans=list(plans))
    return dict(abstraction="1", basis=basis, current=dict(basis), scope=P, rows=rows)


def group(kind, against, common=(), count=2, key="q"):
    return dict(key=key, count=count, kind=kind, common=list(common), against=against)


def report(*groups):
    return dict(state="reviewed", groups=list(groups))


def examples():
    rows = [["x", "q", [P, F]], ["y", "q", [F, P]]]
    pkt = packet(rows)
    yield pkt, report(group("loss", [1, 0]))
    yield packet([rows[0], ["x", "q", [F, P]]]), report(group("blind", [1, 0]))
    # A still delivers at 3. C changes from 4 to 2 without a visible change.
    lanes = ("A", "B", "C")
    yield packet([["x","q",[P,F,F]], ["x","q",[F,F,P]]], lanes, "first", "e2"), report(
        group("blind", [1,0,0]))
    yield packet([["x","q",[P,F,F]], ["x","q",[P,F,P]]], lanes, "by.3", "e3"), report(
        group("common", [None,0,0], ["A"]))
    yield packet([["x","q",[U,U,U]]], lanes, "first", "e4"), report(
        group(U, [None,None,None], count=1))
    yield packet([rows[0], ["y", "q", [F, F]]]), report(group("no_plan", [1, 1]))
    yield packet([rows[0], ["y", "q", [U, P]]]), report(group(U, [None, 0]))
    yield packet([rows[0], ["y", "q", [P, P]]]), report(group("common", [None, 0], ["A"]))
    yield packet([rows[0], ["y", "q", [F, U]]]), report(group(U, [1, 0]))
    yield packet([rows[0], ["z", "p", [P, P]], rows[1], ["y", "q", [P, F]]]), report(
        group("blind", [2, 3], count=3), group("common", [None, None], ["A", "B"], 1, "p"))
    # Each pair can share a decision. The full class cannot.
    yield packet([["x","q",[P,P,F]], ["y","q",[P,F,P]], ["z","q",[F,P,P]]],
                 ("A","B","C")), report(group("loss", [2,1,0], count=3))
    yield packet([["x","q",[U]*512+[P]]], map(str, range(513))), report(
        group("common", [None]*513, ["512"], 1))
    yield pkt | {"scope": U}, dict(state="unproved", groups=[])
    yield pkt | {"scope": F}, dict(state="outside", groups=[])
    yield pkt | {"current": None, "scope": F}, dict(state="stale", groups=[])
    for field in (*KEYS, "plans"):
        new = ["B", "A"] if field == "plans" else "new"
        yield pkt | {"current": pkt["basis"] | {field: new}}, dict(state="stale", groups=[])


def invalid():
    a, b = ["x", "q", [P, F]], ["x", "other", [F, P]]
    pkt = packet([a])
    raw = c.dump(pkt)
    yield from ("null", "[]", raw[:-1], raw + "{}", raw[:-1] + ',"scope":"pass"}',
                raw.replace('"task":', '"task":"duplicate","task":', 1))
    for update in ({"extra":0}, {"scope":True}, {"abstraction":1}, {"current":{}},
                   {"rows":[]}, {"rows":[a,b]}, {"current":None, "rows":[a,b]},
                   {"basis":pkt["basis"] | {"plans":["A","A"]}},
                   {"current":pkt["current"] | {"epoch":""}}):
        yield c.dump(pkt | update)
    for row in (None, [], [False,"q",[P,F]], ["x","q",[P]], ["x","q",[P,0]],
                ["x","x y",[P,F]], ["x",1,[P,F]], ["x","q",[P,F],True]):
        yield c.dump(packet([row]))


def exhaustive():
    # A separate two-plan oracle for two alternative worlds, with and without
    # information loss. Use all three grades including unknown.
    for x, y in product(product((P,F,U), repeat=2), repeat=2):
        joint = [p for p, a, b in zip("AB", x, y) if a == b == P]
        veto = [0 if a == F else 1 if b == F else None for a,b in zip(x,y)]
        for same in (True, False):
            rows = [["x","q",x], ["x" if same else "y","q",y]]
            if joint:
                expected = group("common", veto, joint)
            elif (F,F) in (x,y):
                expected = group("no_plan", [(x,y).index((F,F))]*2)
            elif None not in veto and P in x and P in y:
                expected = group("blind" if same else "loss", veto)
            else:
                expected = group(U, veto)
            yield packet(rows), report(expected)


def comparisons():
    for record, expected in chain(examples(), exhaustive()):
        yield c.dump(record), expected
    for raw in invalid():
        yield raw, None


class AbstractionTests(unittest.TestCase):
    def test_bad_encoding(self):
        raw, expected = next(comparisons())
        self.assertIsNone(evaluate(b"\xff"))
        self.assertIsNone(evaluate(raw.encode("utf-16")))
        self.assertEqual(evaluate(raw.encode("utf-8")), expected)

    def test_review(self):
        for raw, expected in comparisons():
            self.assertEqual(evaluate(raw), expected, raw)


if __name__ == "__main__":
    if sys.argv[1:] == ["--emit"]:
        print(c.dump(next(examples())[0]))
    elif sys.argv[1:] == ["--stdin"]:
        for raw in sys.stdin.buffer:
            print(c.dump(evaluate(raw)))
    elif len(sys.argv) > 2 and sys.argv[1] == "--":
        inputs, outputs = zip(*comparisons(), strict=True)
        c.check(sys.argv[2:], inputs, outputs, timeout=30, offline=True)
        print(f"Abstraction 1: {len(inputs)} comparisons agree")
    else:
        unittest.main()
