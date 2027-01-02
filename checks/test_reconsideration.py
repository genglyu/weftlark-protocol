"""Independent oracle for Reconsideration 1. No task result is inferred."""
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import unittest

CASES = json.loads((Path(__file__).resolve().parents[1] /
                    "profiles/planning/reconsideration-v1-cases.json").read_text())
MAX = 2**63 - 1


def review(line):
    cap, ttl, *events = line.split()
    cap, ttl = int(cap), int(ttl)
    if not (0 <= cap <= MAX and 0 < ttl <= MAX):
        return "invalid"
    replies = []
    last, seq = 0, 0
    closed = False
    pending = expiry = None
    # Count actual deferral recommendations since the latest qualification.
    used = 0
    for item in events:
        tag, when, *args = item.split(",")
        now = int(when)
        if closed or tag == "x" or now < last:
            replies.append("obsolete")
            closed = True
            continue
        last = now
        if expiry is not None and now >= expiry:
            expiry = None
        answer = "invalid"
        if now > MAX:
            pass
        elif tag == "p":
            answer = "hint"
        elif tag == "o":
            number, guard = args
            seq += 1
            if guard in ("o", "p", "b") and int(number) == seq <= MAX:
                pending = None if guard == "b" else now
                if guard == "b":
                    answer = "budget"
                elif guard == "o" and expiry is not None and used < cap:
                    used += 1
                    answer = "defer"
                else:
                    answer = "recheck"
                    expiry = None
        elif tag == "l":
            number, sample, effect = args
            sample = int(sample)
            if (effect in ("f", "u", "?") and pending is not None
                    and int(number) == seq and pending <= sample <= now):
                pending = expiry = None
                if effect == "f" and now < sample + ttl:
                    expiry, used, answer = sample + ttl, 0, "recorded"
                else:
                    answer = "cleared"
        replies.append(answer)
        closed = answer == "invalid"
    return " ".join(replies)


def vectors():
    for _, row, _ in CASES:
        yield row
    prefix = "2 8 o,1,1,o l,2,1,1,f "
    for field in ("receiver", "question", "method", "context", "epoch", "none"):
        yield prefix + f"x,3,{field} o,4,2,o"
    for cap, ttl, guards in product(range(4), (1, 4, MAX), product("opb", repeat=5)):
        seq = [f"{cap} {ttl} o,0,1,o l,0,1,0,f"]
        for i, g in enumerate(guards, 2):
            seq.extend([f"p,{i-1}", f"o,{i-1},{i},{g}"])
        yield " ".join(seq)
    for guard, stamp, when, key, effect in product("opb", range(7), (2, 4, 9),
                                                    range(1, 4), "uf?"):
        yield prefix + f"o,3,2,{guard} l,{when},{key},{stamp},{effect} o,10,3,o"


class Reconsideration(unittest.TestCase):
    def test_cases(self):
        for name, row, expected in CASES:
            with self.subTest(name=name):
                self.assertEqual(review(row), expected)

    def test_budget_and_receipt_bounds(self):
        for row in vectors():
            limit = int(row.split()[0])
            remaining = 0
            seen = False
            for reply in review(row).split():
                if seen:
                    self.assertEqual(reply, "obsolete")
                if reply in ("obsolete", "invalid"):
                    seen = True
                if reply == "recorded":
                    remaining = limit
                elif reply == "defer":
                    remaining -= 1
                    self.assertGreaterEqual(remaining, 0)
                elif reply in ("cleared", "recheck"):
                    remaining = 0

    def test_not_rearmed_by_peer_or_silence(self):
        self.assertEqual(review("4 10 o,0,1,p p,2 p,3 o,4,2,o"), "recheck hint hint recheck")


def compare(command):
    inputs = list(vectors())
    results = subprocess.run(command, input="\n".join(inputs) + "\n", text=True, check=True,
                             timeout=120, capture_output=True).stdout.splitlines()
    if len(results) != len(inputs):
        raise ValueError(f"{len(results)} replies for {len(inputs)} histories")
    for row, actual in zip(inputs, results):
        expected = review(row)
        if actual != expected:
            raise ValueError(f"{row!r}: expected {expected!r}, received {actual!r}")
    print(f"Reconsideration 1: {len(inputs)} histories matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--"] and len(sys.argv) > 2:
        compare(sys.argv[2:])
    else:
        unittest.main()
