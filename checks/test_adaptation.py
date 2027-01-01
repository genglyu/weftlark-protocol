"""Independent interpretation of the synthetic adaptation examples."""
import copy
import json
from pathlib import Path
import re
import unittest

CASES = json.loads((Path(__file__).resolve().parents[1] / "examples/learning/adaptation-cases.json").read_text())


def reconstruct(base, patch):
    result = copy.deepcopy(base)
    for key, value in patch.items():
        if key in ("rules", "facts") and isinstance(value, dict):
            result[key].update(copy.deepcopy(value))
        else:
            result[key] = copy.deepcopy(value)
    return result


def direction(snapshot):
    def require(ok):
        if not ok:
            raise ValueError

    def interval(x):
        require(type(x) is list and len(x) == 2)
        require(all(type(n) is int and -(2**31) <= n < 2**31 for n in x))
        require(x[0] <= x[1])
        return x

    def contains(a, b):
        return a[0] <= b[0] and b[1] <= a[1]

    try:
        pins = ("origin", "parent", "context", "epoch", "mapping", "evidence")
        require(set(snapshot) == set(pins) | {"rules", "facts", "rehearsal", "trial"})
        require(all(type(snapshot[k]) is str and re.fullmatch(r"[0-9a-f]{64}", snapshot[k]) for k in pins))
        if snapshot["origin"] != CASES["snapshot"]["origin"]:
            return "wrong_origin"
        rules, facts = snapshot["rules"], snapshot["facts"]
        require(type(rules) is dict and type(facts) is dict and rules and rules.keys() == facts.keys())
        order = ["compare", "fit", "observe", "review", "refuse"]
        results = []
        for name, rule in rules.items():
            require(re.fullmatch(r"[A-Za-z0-9_.-]+", name))
            require(type(rule) is list and len(rule) >= 1)
            kind = rule[0]
            require(kind in ("capacity", "domain", "fit"))
            require(len(rule) == (5 if kind == "fit" else 3))
            tested = interval(rule[1:3])
            outer = interval(rule[3:5]) if kind == "fit" else None
            if outer is not None:
                require(contains(outer, tested))
            fact = facts[name]
            if fact is None:
                results.append("observe")
                continue
            fact = interval(fact)
            if kind == "capacity":
                results.append("compare" if contains(fact, tested) else "refuse")
            elif contains(tested, fact):
                results.append("compare")
            elif kind == "fit":
                results.append("fit" if contains(outer, fact) else "review")
            else:
                results.append("observe" if max(tested[0], fact[0]) <= min(tested[1], fact[1]) else "review")
        signals = {"pass": "compare", "skipped": "compare", "unknown": "observe", "fail": "review"}
        for key in ("rehearsal", "trial"):
            require(snapshot[key] in signals)
            results.append(signals[snapshot[key]])
        return max(results, key=order.index)
    except (ValueError, TypeError, KeyError):
        return "invalid_assessment"


class AdaptationCases(unittest.TestCase):
    def test_recorded_cases(self):
        self.assertEqual(len(CASES["cases"]), 18)
        self.assertEqual(len({c["name"] for c in CASES["cases"]}), 18)
        for case in CASES["cases"]:
            with self.subTest(case=case["name"]):
                snapshot = reconstruct(CASES["snapshot"], case["patch"])
                self.assertEqual(direction(snapshot), case["expected"])


if __name__ == "__main__":
    unittest.main()
