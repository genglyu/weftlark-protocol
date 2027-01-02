"""Cross Review 1. Independent counts for same-start, read-only verdicts."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import unittest

PATH = Path(__file__).resolve().parents[1] / "profiles/learning/cross-review-v1-cases.json"
CASES = json.loads(PATH.read_text(encoding="utf-8"))
GRADES = "pfu"


def tally(group):
    """Count the two within-trace tables and the paired system transitions."""
    if not group:
        raise ValueError("empty review")
    old, new, changes = Counter(), Counter(), Counter()
    for row in group:
        if len(row) != 6 or not set(row) <= set(GRADES):
            raise ValueError("expected six grades")
        old[row[:3]] += 1
        new[row[3:]] += 1
        changes[row[0:2] + row[3] + row[5]] += 1
    return old, new, changes


def flatten(tables):
    return [table["".join(key)] for table, width in zip(tables, (3, 3, 4))
            for key in product(GRADES, repeat=width)]


def probes():
    yield [row[1] for row in CASES["rows"]]
    grid = ["".join(row) for row in product(GRADES, repeat=6)]
    for row in grid:
        yield [row]
    yield grid
    yield ["pppfff", "fffppp", "fpufpf", "fpufpf"]


def compare(command):
    groups = list(probes())
    result = subprocess.run(command, input="".join(" ".join(g) + "\n" for g in groups),
                            capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise ValueError(f"adapter exited {result.returncode}: {result.stderr[:500]}")
    replies = result.stdout.splitlines()
    if len(replies) != len(groups):
        raise ValueError(f"expected {len(groups)} groups, got {len(replies)}")
    for i, (group, line) in enumerate(zip(groups, replies), 1):
        expected = " ".join(map(str, flatten(tally(group))))
        if line != expected:
            raise ValueError(f"group {i} {group[:2]}: {line!r} != {expected!r}")
    print(f"Cross Review 1: {len(replies)} groups matched")


class CrossReviewTests(unittest.TestCase):
    def test_published_cases(self):
        self.assertEqual(CASES["cross_review"], "1")
        self.assertEqual(CASES["order"], ["truth_0", "v00", "v01", "truth_1", "v10", "v11"])
        self.assertEqual(len({r[0] for r in CASES["rows"]}), len(CASES["rows"]))
        for name, row, change, old, new in CASES["rows"]:
            with self.subTest(case=name):
                self.assertEqual(tally([row]), ({old: 1}, {new: 1}, {change: 1}))

    def test_all_cells_and_margins(self):
        for group in probes():
            old, new, changes = tally(group)
            self.assertEqual(len(flatten((old, new, changes))), 135)
            for table in old, new, changes:
                self.assertEqual(sum(table.values()), len(group))
            for truth, verdict in product(GRADES, repeat=2):
                self.assertEqual(sum(old[truth + verdict + v] for v in GRADES),
                                 sum(n for k, n in changes.items() if k[:2] == truth + verdict))
                self.assertEqual(sum(new[truth + v + verdict] for v in GRADES),
                                 sum(n for k, n in changes.items() if k[2:] == truth + verdict))

    def test_offsetting_regressions_survive(self):
        _, _, changes = tally(["pppfff", "fffppp", "ppuppu"])
        self.assertEqual(changes, {"ppff": 1, "ffpp": 1, "pppu": 1})
        for bad in ([], ["ppppp"], ["pppppx"]):
            with self.assertRaises(ValueError):
                tally(bad)

    def test_projections_cannot_replace_per_start_records(self):
        left, right = ["fpfppp", "fpufff"], ["fpuppp", "fpffff"]
        self.assertEqual(tally(left), tally(right))
        self.assertEqual([sum(row.startswith("fpuf") for row in group)
                          for group in (left, right)], [1, 0])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--"] and len(sys.argv) > 2:
        compare(sys.argv[2:])
    else:
        unittest.main()
