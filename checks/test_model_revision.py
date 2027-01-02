"""Independent Model Revision 1 checks on synthetic windows and complete triples."""
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import unittest

PATH = Path(__file__).resolve().parents[1] / "profiles/learning/model-revision-v1-cases.json"
CASES = json.loads(PATH.read_text(encoding="utf-8"))
GRADES = "pfu"
GRID = ["".join(row) for row in product(GRADES, repeat=6)]


def window(line):
    """The projection supplies typed values, named columns and a checked identity."""
    _, mode, limit, cut, until, first, last, names, frames, *ops = line.split()
    limit, cut, until, first, last = map(int, (limit, cut, until, first, last))
    channels = names.split(",")

    def stop(*replies):
        return " ".join([*replies, *(["closed"] * (1 + len(ops) - len(replies)))])

    if (not 0 < first <= last or not 0 <= cut < until < 2**63
            or len(set(channels)) != len(channels)):
        return stop("invalid")
    values = {}
    sample, ready = -1, -1
    rows = frames.split(",")
    if len(rows) != last - first + 1:
        return stop("history")
    for i, row in enumerate(rows, first):
        seq, s, r, *cells = row.split(":")
        if (int(seq) != i or len(cells) != len(channels) or
                not sample < int(s) <= int(r) <= cut or int(r) < ready):
            return stop("history")
        sample, ready = int(s), int(r)
        values.update({(name, i): cell for name, cell in zip(channels, cells)})

    replies = ["ok"]
    previous = cut
    for op in ops:
        if op.startswith("!"):
            return stop(*replies, "obsolete")
        when, *query = op.split(":")
        if not previous <= int(when) < until:
            return stop(*replies, "time")
        previous = int(when)
        count = len(replies) - 1
        if not query:
            return stop(*replies, f"end:{count}:{count - replies.count('_')}")
        if count >= limit:
            return stop(*replies, "budget")
        key = query[0], int(query[1])
        if key not in values:
            return stop(*replies, "outside")
        replies.append("_" if mode == "mask" else values[key])
    return " ".join(replies)


def tally(codes):
    """Use sets of start indices so equal codes still count as distinct trials."""
    if not codes or any(len(code) != 6 or set(code) - set(GRADES) for code in codes):
        raise ValueError("expected one or more six-grade rows")
    arms = [[code[i:i+2] for code in codes] for i in (0, 2, 4)]
    confirmed = [{i for i, x in enumerate(arm) if x == "pp"} for arm in arms]
    truth = [{g: {i for i, x in enumerate(arm) if x[0] == g} for g in GRADES}
             for arm in arms]
    patterns = [tuple(i in c for c in confirmed) for i in range(len(codes))]
    result = [patterns.count(bits) for bits in product((False, True), repeat=3)]
    for a, b in ((0, 2), (0, 1), (1, 2)):
        result.extend(map(len, (
            truth[a]["f"] & truth[b]["p"], truth[a]["p"] & truth[b]["f"],
            confirmed[b] - confirmed[a], confirmed[a] - confirmed[b],
            truth[a]["u"] | truth[b]["u"],
        )))
    result.extend(arm.count(t + v) for arm in arms for t in GRADES for v in GRADES)
    return result


def windows():
    for name, line, expected in CASES["windows"]:
        if window(line) != expected:
            raise ValueError(f"{name} disagrees with the published answers")
        yield line, expected
    ops = ("2:a:1", "3:b:1", "2:x:1", "4:a:1", "!3:a:1", "2", "!3")
    for mode, limit, a, b in product(("live", "mask"), range(3), ops, ops):
        line = f"W {mode} {limit} 2 4 1 1 a,b 1:0:2:0:_ {a} {b} 3"
        yield line, window(line)


def groups():
    for row in GRID:
        yield [row]
    yield GRID
    yield [row[1] for row in CASES["trials"]]
    yield ["ffppfp", "ffppfp", "ppffpp", "ffpupp"]


class ModelRevisionTests(unittest.TestCase):
    def test_windows(self):
        for line, expected in windows():
            with self.subTest(line=line):
                replies = expected.split()
                self.assertEqual(len(replies), len(line.split()) - 8)
                for i, reply in enumerate(replies):
                    if reply not in ("ok", "_") and not reply.lstrip("-").isdigit():
                        self.assertTrue(all(r == "closed" for r in replies[i+1:]))
                        break

    def test_published_triples(self):
        self.assertEqual(CASES["model_revision"], "1")
        for name, code, bits, *changes in CASES["trials"]:
            with self.subTest(case=name):
                expected = [int(f"{i:03b}" == bits) for i in range(8)]
                expected.extend(map(int, "".join(changes)))
                self.assertEqual(tally([code])[:23], expected)
        for bad in ([], ["ppppp"], ["pppppp", "pppppx"]):
            with self.assertRaises(ValueError):
                tally(bad)

    def test_all_starts_and_changes(self):
        expected = [512, 64, 64, 8, 64, 8, 8, 1] + [81, 81, 72, 72, 405] * 3 + [81] * 27
        self.assertEqual(tally(GRID), expected)
        for rows in groups():
            result = tally(rows)
            self.assertEqual(len(result), 50)
            self.assertEqual(sum(result[:8]), len(rows))
            for i in (23, 32, 41):
                self.assertEqual(sum(result[i:i+9]), len(rows))
            overall, masked, added = (result[i] - result[i+1] for i in (10, 15, 20))
            self.assertEqual(overall, masked + added)

    def test_pair_counts_do_not_determine_the_three_way_intersection(self):
        even = tally(["ffffff", "ffpppp", "ppffpp", "ppppff"])
        odd = tally(["ffffpp", "ffppff", "ppffff", "pppppp"])
        self.assertEqual(even[8:], odd[8:])
        self.assertNotEqual(even[:8], odd[:8])


def compare(command):
    cases = list(windows())
    n = len(cases)
    cases.extend(("T " + " ".join(rows), " ".join(map(str, tally(rows)))) for rows in groups())
    result = subprocess.run(command, input="".join(line + "\n" for line, _ in cases),
                            capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise ValueError(f"reader exited {result.returncode}: {result.stderr[:500]}")
    replies = result.stdout.splitlines()
    for i, (line, expected) in enumerate(cases):
        actual = replies[i] if i < len(replies) else None
        if actual != expected:
            raise ValueError(f"line {i+1} {line!r}: expected {expected!r}, received {actual!r}")
    if len(replies) > len(cases):
        raise ValueError(f"unexpected extra reply {replies[len(cases)]!r}")
    print(f"Model Revision 1 matched {n} windows and {len(cases)-n} groups")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--":
        compare(sys.argv[2:])
    else:
        unittest.main()
