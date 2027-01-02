"""Hypothesis 1 offline projections on synthetic actions and version histories."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import unittest

PATH = Path(__file__).resolve().parents[1] / "profiles/planning/hypothesis-v1-cases.json"
CASES = json.loads(PATH.read_text(encoding="utf-8"))
GRADES = set("pfu")
ROWS = ("k:pppp:pppu", "k:pppu:pppf", "k:pppp:pppf", "k:pppu:uuuu", "x:pppp:pppf")


def action(closed, rows):
    """A row contributes exactly once, regardless of its number of witnesses."""
    if closed not in ("0", "1") or not rows:
        return "syntax"
    width = rows[0].count(":")
    counts = Counter()
    for row in rows:
        flag, *methods = row.split(":")
        if flag not in ("k", "x") or not width or len(methods) != width:
            return "syntax"
        if any(len(m) != 4 or set(m) - GRADES for m in methods):
            return "syntax"
        witnesses = set(methods) & {"pppp", "pppf"}
        if flag == "x":
            counts["excluded"] += 1
        elif len(witnesses) == 2:
            counts["conflict"] += 1
        elif witnesses:
            counts["support" if "pppp" in witnesses else "against"] += 1
        else:
            counts["gap"] += 1
    if counts["excluded"] == len(rows):
        status = "empty"
    elif counts["conflict"]:
        status = "conflict"
    elif counts["against"]:
        status = "opposed"
    elif counts["gap"] or closed == "0":
        status = "open"
    else:
        status = "supported"
    fields = ("support", "against", "conflict", "gap", "excluded")
    return " ".join([status, *(str(counts[name]) for name in fields)])


def history(rows):
    """Compare the new version against sets of starts, never counts of wins."""
    if not rows or len(rows[0]) < 4 or len(rows[0]) % 2:
        return "syntax"
    if any(len(row) != len(rows[0]) or set(row) - GRADES for row in rows):
        return "syntax"
    old_pass = {i for i, r in enumerate(rows) if "p" in r[:-2:2]}
    old_unknown = {i for i, r in enumerate(rows) if "u" in r[:-2:2]} - old_pass
    old_confirmed = {i for i, r in enumerate(rows)
                     if any(r[k:k+2] == "pp" for k in range(0, len(r)-2, 2))}
    passed, failed, unknown = ({i for i, r in enumerate(rows) if r[-2] == g} for g in "pfu")
    confirmed = {i for i, r in enumerate(rows) if r[-2:] == "pp"}
    sets = (old_pass, passed, passed - old_pass - old_unknown, old_pass & failed,
            old_pass & unknown, old_confirmed, confirmed, confirmed - old_confirmed,
            old_confirmed - confirmed, old_unknown & passed)
    return " ".join(str(len(s)) for s in sets)


def answer(line):
    fields = [v for v in line.replace("\t", " ").split(" ") if v]
    if fields[:1] == ["H"] and len(fields) >= 2:
        return action(fields[1], fields[2:])
    if fields[:1] == ["L"]:
        return history(fields[1:])
    return "syntax"


def grid(versions):
    return ["".join(row) for row in product("pfu", repeat=2 * versions)]


def combinations():
    for closed, rows in product("01", product(ROWS, repeat=3)):
        yield "H " + closed + " " + " ".join(rows)
    for claim in product("pfu", repeat=4):
        method = "".join(claim)
        for other in ("pppp", "pppf", "pppu"):
            yield f"H 1 k:{method}:{other}"
    for versions in (2, 3):
        rows = grid(versions)
        for row in rows:
            yield "L " + row
        yield "L " + " ".join(rows)


class HypothesisTests(unittest.TestCase):
    def test_fixed(self):
        self.assertEqual(CASES["hypothesis"], "1")
        names = set()
        for group in ("actions", "history", "syntax"):
            for name, line, expected in CASES[group]:
                with self.subTest(case=name):
                    self.assertNotIn(name, names)
                    names.add(name)
                    self.assertEqual(answer(line), expected)
                    self.assertEqual(expected == "syntax", group == "syntax")

    def test_witness_requirements(self):
        replies = Counter(answer("H 1 k:" + "".join(m)) for m in product("pfu", repeat=4))
        self.assertEqual(replies, {"supported 1 0 0 0 0": 1,
                                   "opposed 0 1 0 0 0": 1,
                                   "open 0 0 0 1 0": 79})

    def test_case_counts_and_method_order(self):
        for line in combinations():
            if line.startswith("H"):
                tag, closed, *rows = line.split()
                expected = answer(line)
                self.assertEqual(sum(map(int, expected.split()[1:])), len(rows))
                swapped = [":".join([flag, b, a]) for flag, a, b in
                           (r.split(":") for r in reversed(rows))]
                self.assertEqual(answer(" ".join([tag, closed, *swapped])), expected)

    def test_version_grid(self):
        self.assertEqual(history(grid(2)), "27 27 9 9 9 9 9 8 8 9")
        self.assertEqual(history(grid(3)), "405 243 27 135 135 153 81 64 136 81")
        for row in grid(3):
            swapped = row[2:4] + row[:2] + row[4:]
            self.assertEqual(history([row]), history([swapped]))
            old, new, won, lost, uncertain, was, now, add, drop, other = map(
                int, history([row]).split())
            self.assertEqual(new - old, won + other - lost - uncertain)
            self.assertEqual(now - was, add - drop)


def compare(command):
    vectors = []
    for group in ("actions", "history", "syntax"):
        for name, line, expected in CASES[group]:
            if answer(line) != expected:
                raise ValueError(f"{name} disagrees with the published answer")
            vectors.append((line, expected))
    vectors.extend((line, answer(line)) for line in combinations())
    result = subprocess.run(command, input="".join(line + "\n" for line, _ in vectors),
                            capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise ValueError(f"reader exited {result.returncode}: {result.stderr[:500]}")
    replies = result.stdout.splitlines()
    for i, (line, expected) in enumerate(vectors):
        actual = replies[i] if i < len(replies) else None
        if actual != expected:
            raise ValueError(f"line {i+1} {line!r}: expected {expected!r}, received {actual!r}")
    if len(replies) > len(vectors):
        raise ValueError(f"unexpected extra reply {replies[len(vectors)]!r}")
    print(f"Hypothesis 1 matched {len(vectors)} projections")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--":
        compare(sys.argv[2:])
    else:
        unittest.main()
