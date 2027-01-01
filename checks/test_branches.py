"""Synthetic practice batches. The expected classes are independent of the selector."""

import copy
import itertools
import sys
import unittest
from pathlib import Path

if __package__:
    from . import conformance as c
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import conformance as c


def batch(
    context, rows, *, task="grip", objectives=("cycle_ms", "peak_mN"), parents=(), ancestry=None
):
    """Each row gives a fixed program, constraint, loss vector, and expected class."""
    req = dict(
        family=c._id([task, "family"]),
        context=c._id(context),
        task=c._id(task),
        plan=c._id([task, objectives]),
        objectives=list(objectives),
        parents=sorted(parents),
        candidates={},
    )
    trials, results, ids = [], {}, {}
    for name, constraint, costs, status in rows:
        roots = sorted((ancestry or {}).get(name, ()))
        child = dict(
            parents=roots, method=c._id(["derive", len(roots)]), artifact=c._id([task, name])
        )
        key = ids[name] = c._id(child)
        req["candidates"][key] = child
        results[key] = status
        if constraint is not None:
            trials.append(
                dict(
                    candidate=key,
                    constraint=constraint,
                    losses=dict(zip(objectives, costs, strict=True)),
                )
            )
    on = c._id(req)
    for t in trials:
        t.update(on=on, evidence=c._id([on, t]))
    return dict(request=req, trials=trials), dict(error=None, on=on, results=results), ids


def grips():
    soft = batch(
        "soft.pads",
        [
            ("light", "pass", (12, 3), "retain"),
            ("quick", "pass", (4, 8), "retain"),
            ("equal", "pass", (4, 8), "retain"),
            ("old", "pass", (12, 8), "dominated"),
        ],
    )
    hard = batch(
        "hard.pads",
        [
            ("light", "pass", (8, 2), "retain"),
            ("quick", "fail", (3, 6), "failed"),
            ("equal", "pass", (9, 2), "dominated"),
            ("old", "pass", (12, 8), "dominated"),
        ],
    )
    _, answer, ids = soft
    retained = [k for k, v in answer["results"].items() if v == "retain"]
    next_round = batch(
        "soft.pads",
        [
            ("cross", "pass", (4, 2), "retain"),
            ("adjust", "pass", (10, 3), "dominated"),
            ("new", "pass", (2, 9), "retain"),
        ],
        parents=retained,
        ancestry={"cross": [ids["quick"], ids["light"]], "adjust": [ids["light"]]},
    )
    return soft, hard, next_round


def cleanup():
    # A protected file was deleted in the fastest trial. No file operations are performed.
    return batch(
        "archive",
        [
            ("selective", "pass", (30, 0), "retain"),
            ("partial", "pass", (10, 4), "retain"),
            ("overdelete", "fail", (1, 0), "failed"),
        ],
        task="cleanup",
        objectives=("elapsed_ms", "files_left"),
    )


def valid():
    yield from grips()
    yield cleanup()
    yield batch(
        "uncertain",
        [
            ("untried", None, (), "unknown"),
            ("partial", "pass", (0, None), "unknown"),
            ("unknown", "unknown", (0, 0), "unknown"),
            ("violated", "fail", (None, None), "failed"),
            ("complete", "pass", (3, 9), "retain"),
        ],
    )
    yield batch("empty", [("pending", None, (), "unknown")])
    yield batch(
        "single",
        [("a", "pass", [0], "retain"), ("b", "pass", [1], "dominated")],
        objectives=["loss"],
    )
    yield batch(
        "wide",
        [
            ("a", "pass", [0] * 513, "retain"),
            ("b", "pass", [0] * 512 + [1], "dominated"),
        ],
        objectives=[f"m{i:03}" for i in range(513)],
    )
    vectors = list(itertools.product((0, 1, 2**32 - 1), repeat=2))

    def status(x, y):
        return "dominated" if x != y and min(x[0] - y[0], x[1] - y[1]) >= 0 else "retain"

    for a, b in itertools.product(vectors, repeat=2):
        yield batch("grid", [("a", "pass", a, status(a, b)), ("b", "pass", b, status(b, a))])


def cases():
    for packet, answer, _ in valid():
        raw = c.dump(packet)
        yield raw, answer
        if '"loss":0' in raw:
            yield raw.replace('"loss":0', '"loss":-0'), answer

    def reject(line, code="invalid_batch"):
        return line, dict(error=code, on=None, results=None)

    (_, _, original), _, (p, _, ids) = grips()
    req = p["request"]
    root = req["parents"][0]
    child = "request.candidates." + ids["cross"]
    first = p["trials"][0]
    for path, value in (
        ("extra", 1),
        ("request.plan", "$delete"),
        ("request.task", "A" * 64),
        ("request.objectives", []),
        ("request.objectives", ["x", "x"]),
        ("request.objectives", ["a", "B"]),
        ("request.objectives", ["bad name"]),
        ("request.parents", [root, root]),
        ("request.parents", req["parents"][::-1]),
        ("request.candidates", {}),
        ("request.candidates.bad", {}),
        (child + ".parents", [root, root]),
        (child + ".parents", req["parents"][::-1]),
        (child + ".method", None),
        (child + ".artifact", "bad"),
        (child + ".extra", 0),
        ("trials", {}),
        ("trials.0.constraint", "maybe"),
        ("trials.0.evidence", None),
        ("trials.0.extra", 1),
        ("trials.0.losses.bad name", None),
    ):
        q = copy.deepcopy(p)
        c._patch(q, {path: value})
        yield reject(c.dump(q))
    for bad in (True, -1, 2**32, 1.0, "1", [], {}):
        q = copy.deepcopy(p)
        q["trials"][0]["losses"]["cycle_ms"] = bad
        yield reject(c.dump(q))
    line = c.dump(p)
    yield reject("{")
    yield reject('{"trials":[],' + line[1:])
    yield reject(line.replace('"cycle_ms":', '"cycle_ms":0,"cycle_ms":', 1))
    yield reject(line.replace('"cycle_ms":4', '"cycle_ms":4e0', 1))
    for path, value in (
        (child + ".method", c._id("changed")),
        ("request.parents", sorted([*req["parents"], ids["new"]])),
        ("request.parents", [original["old"]]),
    ):
        q = copy.deepcopy(p)
        c._patch(q, {path: value})
        yield reject(c.dump(q), "wrong_lineage")
    for path, value in (
        ("request.context", c._id("hard.pads")),
        ("request.plan", c._id("other.plan")),
        ("trials.0.on", c._id("other")),
        ("trials.0.candidate", root),
        ("trials.1.candidate", first["candidate"]),
        ("trials.1.evidence", first["evidence"]),
        ("trials.0.losses.cycle_ms", "$delete"),
        ("trials.0.losses.extra", 0),
    ):
        q = copy.deepcopy(p)
        c._patch(q, {path: value})
        yield reject(c.dump(q), "wrong_trial")


def series_cases():
    def series(*rounds, error=None):
        line = c.dump([r[0] for r in rounds])
        return line, dict(error=error, rounds=None if error else [r[1] for r in rounds])

    def follow(parent=None, name="fresh", context="soft.pads"):
        roots = [] if parent is None else [parent]
        return batch(
            context, [(name, "pass", (4, 8), "retain")], parents=roots, ancestry={name: roots}
        )

    soft, hard, second = grips()
    pending = batch("soft.pads", [("pending", None, (), "unknown")])
    carry = follow(soft[2]["quick"], "quick")  # Same artifact under a new child identity.
    third = follow(second[2]["cross"])
    yield series(soft)
    yield series(soft, second, third)
    yield series(soft, carry)
    yield series(pending, follow())

    for rounds in (
        (second,),  # No predecessor.
        (soft, follow(soft[2]["old"])),  # Dominated.
        (hard, follow(hard[2]["quick"], context="hard.pads")),  # Failed.
        (pending, follow(pending[2]["pending"])),
        (pending, pending),  # Untested candidates also consume their identities.
        (soft, second, carry),  # A grandparent cannot skip a round.
        (soft, second, follow(name="quick")),  # Old key with fresh evidence.
        (soft, second, soft),  # Both the candidate and its evidence are repeated.
    ):
        yield series(*rounds, error="wrong_parent")
    unused = copy.deepcopy(pending)
    unused[0]["request"]["parents"] = [soft[2]["old"]]
    yield series(soft, unused, error="wrong_parent")  # Check even unreferenced parents.
    yield series(soft, hard, error="wrong_cohort")
    for field in ("family", "task", "plan", "objectives"):
        changed = copy.deepcopy(pending)
        changed[0]["request"][field] = ["cost"] if field == "objectives" else c._id("other")
        yield series(soft, changed, error="wrong_cohort")

    replay = copy.deepcopy(third)
    replay[0]["trials"][0]["evidence"] = soft[0]["trials"][0]["evidence"]
    yield series(soft, second, replay, error="reused_evidence")
    bad = copy.deepcopy(hard)
    bad[0]["trials"][0]["on"] = soft[1]["on"]
    yield series(soft, bad, error="wrong_trial")
    bad[0]["request"]["parents"] = [hard[2]["quick"]]
    yield series(soft, bad, error="wrong_lineage")
    bad[0]["trials"][0]["constraint"] = "invalid"
    yield series(soft, bad, error="invalid_batch")
    yield series(soft, hard, bad, error="wrong_cohort")  # Earliest failing round.
    for raw in ("[]", "{}", "["):
        yield raw, dict(error="invalid_series", rounds=None)


class BranchTests(unittest.TestCase):
    def test_context_and_children(self):
        (soft, a, ids), (hard, b, other), (next_, _, kids) = grips()
        self.assertEqual(
            a["on"], "d85bbf48b089136e8278e2afe0db99c99ca36429d9094a4bf4aa7cf243161adc"
        )
        self.assertEqual(ids, other)
        self.assertEqual(soft["request"]["candidates"], hard["request"]["candidates"])
        self.assertNotEqual(a["on"], b["on"])
        self.assertEqual(a["results"][ids["quick"]], "retain")
        self.assertEqual(b["results"][ids["quick"]], "failed")
        parents = next_["request"]["parents"]
        self.assertEqual(parents, sorted(k for k, v in a["results"].items() if v == "retain"))
        born = next_["request"]["candidates"]
        self.assertEqual(
            [len(born[kids[name]]["parents"]) for name in ("cross", "adjust", "new")], [2, 1, 0]
        )

    def test_nondominated(self):
        for p, answer, _ in valid():
            self.assertEqual(c._id(p["request"]), answer["on"])
            for key, child in p["request"]["candidates"].items():
                self.assertEqual(c._id(child), key)
                self.assertTrue(set(child["parents"]) <= set(p["request"]["parents"]))
            grades = {k: "unknown" for k in p["request"]["candidates"]}
            eligible = {}
            for trial in p["trials"]:
                self.assertEqual(trial["on"], answer["on"])
                key, costs = trial["candidate"], trial["losses"]
                if trial["constraint"] == "fail":
                    grades[key] = "failed"
                elif trial["constraint"] == "pass" and None not in costs.values():
                    eligible[key] = costs
            for key, x in eligible.items():
                better = any(y != x and all(y[k] <= x[k] for k in x) for y in eligible.values())
                grades[key] = "dominated" if better else "retain"
            self.assertEqual(answer["results"], grades)

    def test_distinct(self):
        rows = list(cases())
        self.assertEqual(len(rows), len({line for line, _ in rows}))

    def test_series(self):
        for raw, expected in series_cases():
            if expected["error"]:
                self.assertIsNone(expected["rounds"])
                continue
            allowed, seen = set(), set()
            for p, answer in zip(c.load(raw), expected["rounds"], strict=True):
                self.assertEqual(answer["on"], c._id(p["request"]))
                self.assertTrue(set(p["request"]["parents"]) <= allowed)
                self.assertTrue(seen.isdisjoint(p["request"]["candidates"]))
                seen.update(p["request"]["candidates"])
                allowed = {k for k, v in answer["results"].items() if v == "retain"}


if __name__ == "__main__":
    if sys.argv[1:] == ["--emit"]:
        print(c.dump(grips()[0][0]))
    elif len(sys.argv) > 2 and sys.argv[1] == "--":
        inputs, answers = zip(*cases(), strict=True)
        c.check(sys.argv[2:], inputs, answers, timeout=30, offline=True)
        print(f"Branch selection agrees on {len(inputs)} batches")
        inputs, answers = zip(*series_cases(), strict=True)
        c.check([*sys.argv[2:], "--series"], inputs, answers, timeout=30, offline=True)
        print(f"Branch selection agrees on {len(inputs)} series")
    else:
        unittest.main()
