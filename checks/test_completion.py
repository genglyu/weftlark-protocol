"""Completion 1. Compare a read-only adapter with independent terminal evidence."""
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import unittest

DATA = Path(__file__).resolve().parents[1] / "profiles/execution/completion-v1-cases.json"
TABLE = json.loads(DATA.read_text(encoding="utf-8"))
ITEMS = ("pass", "fail", "unknown", "missing", "shared", "expired", "wrong")
COVER = ("none", "complete", "different", "expired", "shared")


def expected(scope, subjects, coverage):
    """Subjects are frozen slots, not the list of visible or actionable objects."""
    if (scope not in ("named", "survey", "allow_empty")
            or scope == "named" and (not subjects or coverage != "none")
            or coverage not in COVER or not set(subjects) <= set(ITEMS)):
        raise ValueError((scope, subjects, coverage))
    passed, failed = subjects.count("pass"), subjects.count("fail")
    unknown = len(subjects) - passed - failed
    basis = ("named" if scope == "named" else
             "confirmed" if coverage == "complete" else "unproved")
    if failed or (basis == "confirmed" and not subjects and scope == "survey"):
        target = "fail"
    elif basis != "unproved" and not unknown:
        target = "pass"
    else:
        target = "unknown"
    return [target, basis, passed, failed, unknown]


def probes():
    for case, scope, subjects, coverage, *answer in TABLE["rows"]:
        yield case, scope, subjects, coverage, answer
    for n in range(4):
        for subjects in product(ITEMS, repeat=n):
            for scope in ("named", "survey", "allow_empty"):
                if scope == "named" and not n:
                    continue
                for cover in ("none",) if scope == "named" else COVER:
                    yield "grid", scope, subjects, cover, expected(scope, subjects, cover)


def compare(command):
    # No answer or case name goes to the adapter. Preserve empty subject lists.
    rows = list(probes())
    lines = [f"{s}\t{','.join(xs) or '-'}\t{c}\n" for _, s, xs, c, _ in rows]
    result = subprocess.run(command, input="".join(lines), text=True, capture_output=True)
    if result.returncode:
        raise ValueError(f"adapter exited {result.returncode}: {result.stderr[:500]}")
    actual = result.stdout.splitlines()
    if len(actual) != len(rows):
        raise ValueError(f"expected {len(rows)} replies, got {len(actual)}")
    for i, ((name, *_, answer), line) in enumerate(zip(rows, actual)):
        want = "\t".join(map(str, answer))
        if line != want:
            raise ValueError(f"{i+1} {name} {lines[i].strip()!r}: {line!r} != {want!r}")
    print(f"Completion 1: {len(rows)} replies matched")


class CompletionTests(unittest.TestCase):
    def test_published_answers(self):
        self.assertEqual(TABLE["completion"], "1")
        self.assertEqual(TABLE["columns"], [
            "case", "scope", "subjects", "coverage", "target", "basis", "passed", "failed", "unknown"])
        ids = [row[0] for row in TABLE["rows"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue({"in_rack", "occluded", "skipped", "slipped", "stale",
                         "empty_ok", "empty_gap", "need_one", "not_all"} <= set(ids))
        for name, scope, subjects, coverage, *answer in TABLE["rows"]:
            with self.subTest(name=name):
                self.assertEqual(answer, expected(scope, subjects, coverage))

    def test_coverage_and_failures(self):
        for _, scope, subjects, coverage, answer in probes():
            target, basis, passed, failed, unknown = answer
            self.assertEqual(passed + failed + unknown, len(subjects))
            if target == "pass":
                self.assertTrue(all(x == "pass" for x in subjects))
                self.assertTrue(scope == "named" or coverage == "complete")
                self.assertTrue(subjects or scope == "allow_empty")
            if "fail" in subjects:
                self.assertEqual(target, "fail")
            if "fail" not in subjects and basis == "unproved":
                self.assertEqual(target, "unknown")
        with self.assertRaises(ValueError):
            expected("named", [], "none")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--"] and len(sys.argv) > 2:
        compare(sys.argv[2:])
    else:
        unittest.main()
