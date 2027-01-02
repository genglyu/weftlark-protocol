"""Independent projection for Evidence Window 1. No measured value is inferred here."""
from itertools import combinations, product
import json
from pathlib import Path
import subprocess
import sys
import unittest

CASES = json.loads((Path(__file__).resolve().parents[1] /
                    "profiles/execution/evidence-window-v1-cases.json").read_text())


def review(row):
    current, tick, first, last, grades = row.split()
    if current != "ok":
        return "obsolete"
    now = int(tick)
    if not 22 <= now <= 25:
        return "time"
    attempts = valid = previous = 0
    for start, record in ((10, first), (20, last)):
        if record == "skip":
            continue
        attempts += 1
        if record == "miss":
            continue
        binding, seq, phase, low, high, ready = record.split(",")
        if binding != "ok":
            return "binding"
        if phase != "after":
            return "phase"
        if not (start <= int(low) <= int(high) <= start + 2 and
                int(high) <= int(ready) <= now):
            return "time"
        if int(seq) <= previous:
            return "order"
        previous = int(seq)
        valid += 1
    if grades == "-":
        outcome = "conflict"
    elif set(grades) == {"p"}:
        outcome = "pass"
    elif set(grades) == {"f"}:
        outcome = "fail"
    else:
        outcome = "unknown"
    return f"{attempts} {valid} {outcome}"


def vectors():
    yield from (row for _, row, _ in CASES)
    for size in range(6):
        for items in product("pfu", repeat=size):
            yield "ok 22 ok,1,after,10,10,10 miss " + ("".join(items) or "-")
    for now, seq, low, high, ready in product(
            range(21, 27), range(4), range(19, 24), range(19, 24), range(19, 27)):
        yield f"ok {now} ok,1,after,10,12,12 ok,{seq},after,{low},{high},{ready} pp"


class EvidenceWindow(unittest.TestCase):
    def test_cases(self):
        for name, row, result in CASES:
            with self.subTest(case=name):
                self.assertEqual(review(row), result)

    def test_refinement(self):
        def assess(items):
            row = "ok 22 miss skip " + ("".join(items) or "-")
            return review(row).split()[-1]

        for size in range(6):
            for items in product("pfu", repeat=size):
                result = assess(items)
                self.assertEqual(result == "conflict", not items)
                for symbol, label in (("p", "pass"), ("f", "fail")):
                    self.assertEqual(result == label, bool(size) and items.count(symbol) == size)
                if result in ("pass", "fail"):
                    for n in range(1, size + 1):
                        for subset in combinations(items, n):
                            self.assertEqual(assess(subset), result)


def check(command):
    rows = list(vectors())
    answers = subprocess.run(command, input="\n".join(rows) + "\n", capture_output=True,
                             text=True, check=True).stdout.splitlines()
    if len(answers) != len(rows):
        sys.exit(f"Expected {len(rows)} replies, got {len(answers)}")
    for row, actual in zip(rows, answers):
        if actual != review(row):
            sys.exit(f"{row} expected {review(row)}, got {actual}")
    print(f"Evidence Window 1 matched {len(rows)} projections")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--"]:
        check(sys.argv[2:])
    else:
        unittest.main()
