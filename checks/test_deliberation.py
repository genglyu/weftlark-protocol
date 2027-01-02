"""Independent Deliberation 1 projections for bounded search and matched outcomes."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import unittest

PATH = Path(__file__).resolve().parents[1] / "profiles/planning/deliberation-v1-cases.json"
CASES = json.loads(PATH.read_text(encoding="utf-8"))
GROUPS = ("decisions", "attribution", "syntax")
MAX_NS = (1 << 63) - 1
MAX_COUNT = (1 << 32) - 1
CANDIDATES = ("-", "ip", "if", "iu", "ap", "af", "au")


def unsigned(text, bound=MAX_NS):
    if not (1 <= len(text) <= len(str(bound)) and text.isascii() and text.isdigit()):
        raise ValueError("expected unsigned decimal")
    number = int(text)
    if number > bound or str(number) != text:
        raise ValueError("noncanonical or out of range")
    return number


def grades(text, length):
    if len(text) != length or set(text) - set("pfu"):
        raise ValueError("invalid grades")
    return text


def parse_event(text, original):
    now, window, candidate = text.split("/")
    if candidate not in CANDIDATES and (original is None or candidate not in (".", "~")):
        raise ValueError("invalid input")
    if window == "=" and original is not None:
        cut = original
    elif window in ("!", "?", "x"):
        cut = window
    else:
        reply, effect, response, completion, finish, fallback, retreat = (
            unsigned(v) for v in window.split(","))
        cut = max(0, min(reply, effect - response, completion - finish, fallback - retreat))
    return unsigned(now), cut, candidate


def search(signal, methods, events):
    """Consume methods only once. A pending ticket retains its original endpoint."""
    remaining = iter(enumerate(methods, 1))
    last, cut, pending = 0, MAX_NS, None
    for now, limit, candidate in events:
        if limit == "!":
            yield "required"
            return
        if 0 in methods:
            yield "invalid"
            return
        if limit == "x":
            yield "obsolete"
            return
        if now < last:
            yield "clock"
            return
        if limit == "?":
            yield "unproved"
            return
        last, cut = now, min(cut, limit)
        if now >= cut:
            yield "late"
            return
        if pending is not None:
            index, until = pending
            if now >= until:
                yield "timeout"
                return
            if candidate == ".":
                yield f"wait/{index}/{until}"
                continue
            if candidate == "~":
                yield "mismatch"
                return
        if candidate == "ap" or (candidate == "ip" and signal == "nominal"):
            yield "offer/" + candidate[0]
            return
        for index, length in remaining:
            if length is not None and length <= cut - now:
                pending = index, now + length
                yield f"ask/{index}/{now + length}"
                break
        else:
            yield "exhausted"
            return


def decisions(pair, roster, steps):
    pair = grades(pair, 2)
    signal = "deviation" if "f" in pair else "nominal" if pair == "pp" else "uncertain"
    methods = [] if roster == "-" else [
        None if item == "?" else unsigned(item) for item in roster.split(",")]
    first = parse_event(steps[0], None)
    # Parse every step, even after a terminal result.
    events = [first, *(parse_event(step, first[1]) for step in steps[1:])]
    replies = list(search(signal, methods, events))
    return " ".join([signal, *replies, *(["closed"] * (len(steps) - len(replies)))])


def outcomes(arm):
    physical, online, exited = grades(arm, 3)
    confirmed = "f" if "f" in arm[:2] else "p" if physical == online == "p" else "u"
    return physical, confirmed, exited


def attribution(count, enabled, disabled):
    n = unsigned(count, MAX_COUNT)
    actual = outcomes(enabled)
    if disabled == "-":
        return "unknown unknown unknown" if n else "unasked unasked unasked"
    if not n:
        raise ValueError("unexpected control")
    pairs = zip(actual, outcomes(disabled))
    movement = {"pp": "both", "pf": "gain", "fp": "loss", "ff": "neither"}
    return " ".join(movement.get(a + b, "unknown") for a, b in pairs)


def answer(line):
    fields = [s for s in line.replace("\t", " ").split(" ") if s]
    try:
        if fields[:1] == ["D"] and len(fields) >= 4:
            return decisions(fields[1], fields[2], fields[3:])
        if fields[:1] == ["A"] and len(fields) == 4:
            return attribution(*fields[1:])
    except ValueError:
        return "syntax"
    return "syntax"


def combinations():
    for bits in product("pfu", repeat=6):
        yield "A 1 " + "".join(bits[:3]) + " " + "".join(bits[3:])
    for bits in product("pfu", repeat=3):
        for count in (0, MAX_COUNT):
            yield f"A {count} {''.join(bits)} -"
    for pair, initial, response in product(product("pfu", repeat=2), CANDIDATES,
                                           (*CANDIDATES, ".", "~")):
        yield f"D {''.join(pair)} ?,10,5,2 1/6,6,0,6,0,6,0/{initial} 4/=/{response} 5/=/ap"
    for length, advance, limit, response in product(
        ("0", "?", "2", "3", "5", "6", str(MAX_NS)), range(8),
        ("=", "!", "?", "x", "4,9,0,9,0,9,0", "8,8,0,8,0,8,0"), (".", "~", "-", "ip", "ap")
    ):
        yield f"D pf {length},1 1/6,8,1,8,0,8,0/- {advance}/{limit}/{response} 6/=/ap"


class DeliberationTests(unittest.TestCase):
    def test_fixed(self):
        self.assertEqual(CASES["deliberation"], "1")
        names = set()
        for group in GROUPS:
            for name, line, expected in CASES[group]:
                with self.subTest(case=name):
                    self.assertNotIn(name, names)
                    names.add(name)
                    self.assertEqual(answer(line), expected)
                    self.assertEqual(expected == "syntax", group == "syntax")

    def test_signal_and_incumbent(self):
        results = Counter()
        for a, b in product("pfu", repeat=2):
            replies = answer(f"D {a}{b} - 0/1,1,0,1,0,1,0/ip")
            results[replies] += 1
        self.assertEqual(results, {"nominal offer/i": 1, "uncertain exhausted": 3,
                                   "deviation exhausted": 5})

    def test_cut_at_each_constraint(self):
        for column, reserve in ((0, 0), (1, 3), (3, 7), (5, 11)):
            values = [30, 30, 0, 30, 0, 30, 0]
            values[column] = 15 + reserve
            if reserve:
                values[column + 1] = reserve
            window = ",".join(map(str, values))
            opening = f"D pp 6,5 10/{window}/-"
            self.assertEqual(answer(opening + " 14/=/ap"), "nominal ask/2/15 offer/a")
            self.assertEqual(answer(opening + " 15/=/ap"), "nominal ask/2/15 late")

    def test_no_reopening(self):
        for line in combinations():
            if line.startswith("D "):
                replies = answer(line).split()[1:]
                self.assertEqual(len(replies), 3)
                for i, word in enumerate(replies):
                    if not word.startswith(("ask/", "wait/")):
                        self.assertEqual(replies[i+1:], ["closed"] * (2 - i))
                        break

    def test_treatment_swap_and_repeated_requests(self):
        inverse = dict(both="both", neither="neither", gain="loss", loss="gain", unknown="unknown")
        for bits in product("pfu", repeat=6):
            a, b = "".join(bits[:3]), "".join(bits[3:])
            result = answer(f"A 1 {a} {b}")
            self.assertEqual(result, answer(f"A {MAX_COUNT} {a} {b}"))
            self.assertEqual([inverse[v] for v in result.split()], answer(f"A 1 {b} {a}").split())

    def test_long_integer(self):
        digits = "9" * 5000
        for line in (f"A {digits} ppp -", f"D pp {digits} 0/!/-", f"D pp - {digits}/?/-"):
            self.assertEqual(answer(line), "syntax")


def compare(command):
    vectors = []
    for group in GROUPS:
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
    print(f"Deliberation 1 matched {len(vectors)} projections")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--":
        compare(sys.argv[2:])
    else:
        unittest.main()
