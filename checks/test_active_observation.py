"""Example projection of the two cross-readings on retained known outcomes."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import unittest

if __package__:
    from . import test_cross_review as review
else:
    import test_cross_review as review

PATH = Path(__file__).resolve().parents[1] / "examples/learning/active-observation-cases.json"
CASES = json.loads(PATH.read_text(encoding="utf-8"))
LEFT = ["pupppp", "puupup"]
RIGHT = ["puppup", "puuppp"]


def resolved(rows):
    review.tally(rows)  # enforce the same six-grade input contract
    return Counter(t + a + b for t, old, a, u, b, new in rows
                   if old == "u" and t == u == new and t in "pf")


def projection(rows):
    cells = resolved(rows)
    return " ".join(str(cells["".join(key)])
                    for key in product("pf", review.GRADES, review.GRADES))


def compare(command):
    groups = [LEFT, RIGHT, [row for _, row, _ in CASES["rows"]], *review.probes()]
    result = subprocess.run(command, input="".join(" ".join(g) + "\n" for g in groups),
                            capture_output=True, text=True, timeout=120, check=True)
    replies = result.stdout.splitlines()
    if len(replies) != len(groups):
        raise ValueError(f"expected {len(groups)} groups, got {len(replies)}")
    for i, (group, line) in enumerate(zip(groups, replies), 1):
        expected = projection(group)
        if line != expected:
            raise ValueError(f"group {i} {group[:2]}: {line!r} != {expected!r}")
    print(f"Active observation: {len(groups)} groups matched")


class ActiveObservationTests(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(CASES["order"], review.CASES["order"])
        for label, row, cell in CASES["rows"]:
            with self.subTest(label=label):
                self.assertEqual(resolved([row]), {cell: 1} if cell else {})

    def test_loss_of_joint_information(self):
        self.assertEqual(review.tally(LEFT), review.tally(RIGHT))
        self.assertEqual(resolved(LEFT), {"ppp": 1, "puu": 1})
        self.assertEqual(resolved(RIGHT), {"ppu": 1, "pup": 1})

    def test_full_grid(self):
        rows = ["".join(x) for x in product("pfu", repeat=6)]
        self.assertEqual(projection(rows * 2).split(), ["2"] * 18)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--"] and len(sys.argv) > 2:
        compare(sys.argv[2:])
    else:
        unittest.main()
