"""Application-level rail example. No implementation imports or device access."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

DATA = Path(__file__).resolve().parents[1] / "examples/decisions/feedback-cases.json"
TABLE = json.loads(DATA.read_text(encoding="utf-8"))
CASES = {
    "normal", "slip", "bias", "same", "calibration", "untraced", "missing",
    "held", "jam", "jam_held", "budget", "recover", "silent", "stale",
}


def expected(case):
    # Independently calculate the plant endpoint and the number of accepted pulses.
    offset = 5 if case in {"same", "calibration", "bias"} else 0
    jam = case in {"jam", "jam_held"}
    x = writes = 0
    while x + offset < 47:
        if ((jam or case == "silent") and writes == 3) or (case == "budget" and writes == 2):
            break
        writes += 1
        dx = min(10, 47 - x - offset)
        if not jam:
            x += dx // 2 if case == "slip" and writes == 2 else dx
    cause = "finished"
    if jam or case == "budget":
        cause = "revoked"
    if case == "silent":
        cause = "help_expired"
    control = {"encoder", "zero"}
    station = {"scale", "bench"}
    if case == "calibration":
        station = {"scale", "zero"}
    if case == "same":
        station = control
    if case in {"untraced", "missing"}:
        station = None
    outcome = "unknown"
    if cause == "finished" and station and control.isdisjoint(station):
        outcome = "success" if abs(x - 47) <= 1 else "failure"
    held = case in {"missing", "held", "jam_held"}
    return [case, x, writes, writes, int(case in {"recover", "silent"}),
            "retiring" if held else "closed", cause, outcome]


class FeedbackTests(unittest.TestCase):
    def test_fixture(self):
        self.assertEqual(TABLE["columns"], [
            "case", "mm", "writes", "acks", "asks", "phase", "cause", "outcome"])
        self.assertCountEqual([x[0] for x in TABLE["rows"]], CASES)
        for row in TABLE["rows"]:
            with self.subTest(case=row[0]):
                self.assertTrue(all(type(v) is int for v in row[1:5]))
                self.assertEqual(row, expected(row[0]))

    def test_adapter_comparison(self):
        lines = ["\t".join(map(str, row)) for row in TABLE["rows"]]
        header = "\t".join(TABLE["columns"])
        compare("\n".join([header, *lines]))
        for bad in (lines[:-1], lines[::-1], lines + [lines[0]],
                    [line.replace("unknown", "success") for line in lines]):
            with self.assertRaises(ValueError):
                compare("\n".join([header, *bad]))


def compare(report):
    lines = report.splitlines()
    for number, row in enumerate([TABLE["columns"], *TABLE["rows"]], start=1):
        got = lines[number - 1] if number <= len(lines) else None
        want = "\t".join(map(str, row))
        if got != want:
            raise ValueError(f"line {number} expected {want!r}, got {got!r}")
    if len(lines) != len(TABLE["rows"]) + 1:
        raise ValueError("extra output after the last scenario")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--"]:
        if not sys.argv[2:]:
            raise SystemExit("expected an offline example command after --")
        result = subprocess.run(sys.argv[2:], check=True, stdout=subprocess.PIPE,
                                text=True, encoding="utf-8", timeout=30)
        compare(result.stdout)
        print(f"feedback matched {len(TABLE['rows'])} application scenarios")
    else:
        unittest.main()
