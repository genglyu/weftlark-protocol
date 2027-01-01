"""Independent Identification 1 examples and optional JSON Lines comparison."""
import copy
import hashlib
import json
from pathlib import Path
import re
import sys
import unittest


def load(text):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate key")
        return obj

    def no_number(_):
        raise ValueError("non-integer")

    return json.loads(text, object_pairs_hook=unique, parse_float=no_number, parse_constant=no_number)


def H(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def answer(next_, reason, candidate=None):
    return dict(next=next_, reason=reason, candidate=candidate)


def identify(p):
    def require(ok):
        if not ok:
            raise ValueError("invalid")

    def fields(v, names):
        require(type(v) is dict and v.keys() == set(names.split()))

    def token(v):
        return type(v) is str and re.fullmatch(r"[A-Za-z0-9_.-]+", v)

    def digest(v):
        return type(v) is str and re.fullmatch(r"[0-9a-f]{64}", v)

    def integer(v, lo, hi):
        return type(v) is int and lo <= v <= hi

    def ns(v):
        return type(v) is str and re.fullmatch(r"0|[1-9][0-9]{0,18}", v) and int(v) < 2**63

    def grade(v):
        return type(v) is str and v in ("pass", "fail", "unknown")

    try:
        fields(p, "plan current now_ns fit checks")
        plan, fit, checks = p["plan"], p["fit"], p["checks"]
        fields(plan, "identification attempt assessment family method criterion issued_ns until_ns probes witnesses parameters")
        require(plan["identification"] == "1" and token(plan["attempt"]))
        require(all(digest(plan[k]) for k in ("assessment", "family", "method", "criterion")))
        require(ns(plan["issued_ns"]) and ns(plan["until_ns"]) and int(plan["issued_ns"]) < int(plan["until_ns"]))
        require(all(integer(plan[k], 1, 2**32-1) for k in ("probes", "witnesses")))
        params = plan["parameters"]
        require(type(params) is dict and params)
        for key, spec in params.items():
            require(token(key) and type(spec) is list and len(spec) == 4)
            domain, unit, lo, hi = spec
            require(domain in ("body", "environment") and token(unit))
            require(integer(lo, -2**31, 2**31-1) and integer(hi, -2**31, 2**31-1) and lo <= hi)
        require(p["current"] is None or digest(p["current"]))
        require(ns(p["now_ns"]))
        fields(fit, "plan samples values identifiable envelope evidence")
        require(digest(fit["plan"]) and digest(fit["evidence"]))
        require(type(fit["samples"]) is list and all(digest(x) for x in fit["samples"]))
        require(grade(fit["identifiable"]) and grade(fit["envelope"]))
        values = fit["values"]
        if values is not None:
            require(type(values) is dict and values.keys() == params.keys())
            require(all(integer(x, -2**31, 2**31-1) for x in values.values()))
        require(type(checks) is list)
        for c in checks:
            fields(c, "fit sample result")
            require(digest(c["fit"]) and digest(c["sample"]) and grade(c["result"]))
    except (ValueError, TypeError, KeyError):
        return answer("invalid", "invalid_identification")

    plan_id, fit_id = H(plan), H(fit)
    if p["current"] != plan_id:
        return answer("discard", "obsolete_plan")
    if not int(plan["issued_ns"]) <= int(p["now_ns"]) < int(plan["until_ns"]):
        return answer("discard", "outside_window")
    if fit["plan"] != plan_id:
        return answer("discard", "wrong_plan")
    if any(c["fit"] != fit_id for c in checks):
        return answer("discard", "wrong_fit")
    if len(fit["samples"]) > plan["probes"] or len(checks) > plan["witnesses"]:
        return answer("discard", "budget")
    samples = fit["samples"] + [c["sample"] for c in checks]
    if len(samples) != len(set(samples)):
        return answer("discard", "reused_sample")
    if any(c["result"] == "fail" for c in checks):
        return answer("review", "contradicted")
    if fit["envelope"] == "fail":
        return answer("review", "outside_envelope")
    if values is not None and any(not spec[2] <= values[k] <= spec[3] for k, spec in params.items()):
        return answer("review", "out_of_range")
    if len(fit["samples"]) < plan["probes"]:
        return answer("observe", "missing_probe")
    if fit["identifiable"] != "pass":
        return answer("observe", "unidentifiable")
    if values is None:
        return answer("observe", "missing_fit")
    if fit["envelope"] == "unknown":
        return answer("observe", "uncertain")
    if len(checks) < plan["witnesses"] or any(c["result"] == "unknown" for c in checks):
        return answer("observe", "missing_witness")
    return answer("compare", "ready", H(dict(plan=plan_id, fit=fit_id, checks=H(checks))))


def respond(raw):
    try:
        return identify(load(raw))
    except (ValueError, TypeError, OverflowError, RecursionError):
        return answer("invalid", "invalid_identification")


def fixture(table, case):
    p = copy.deepcopy(table["base"])

    def patch(changes):
        for path, value in changes.items():
            parts = path.split("/")
            parent = p
            for part in parts[:-1]:
                parent = parent[int(part)] if isinstance(parent, list) else parent[part]
            key = int(parts[-1]) if isinstance(parent, list) else parts[-1]
            parent[key] = copy.deepcopy(value)

    patch(case.get("before", {}))
    p["current"] = H(p["plan"])
    p["fit"]["plan"] = H(p["plan"])
    for check in p["checks"]:
        check["fit"] = H(p["fit"])
    patch(case.get("after", {}))
    return p


TABLE = (Path(__file__).resolve().parents[1] / "profiles/learning/identification-v1-cases.json")


class IdentificationTests(unittest.TestCase):
    def test_cases(self):
        table = load(TABLE.read_text())
        self.assertGreaterEqual(len(table["cases"]), 20)
        self.assertEqual(len({c["name"] for c in table["cases"]}), len(table["cases"]))
        for case in table["cases"]:
            with self.subTest(case=case["name"]):
                raw = case.get("raw") or json.dumps(fixture(table, case))
                expected = answer(*case["expected"])
                self.assertEqual(json.dumps(respond(raw), sort_keys=True),
                                 json.dumps(expected, sort_keys=True))

    def test_strict_numbers_and_duplicate_keys(self):
        self.assertEqual(load('{"x":-0}'), {"x": 0})
        for raw in ('{"a":1,"a":2}', '{"x":1.0}', '{"x":1e2}', '{"x":NaN}'):
            with self.assertRaises(ValueError):
                load(raw)


def main():
    if sys.argv[1:] == ["--stdin"]:
        for line in sys.stdin:
            print(json.dumps(respond(line), separators=(",", ":")), flush=True)
    elif len(sys.argv) > 2 and sys.argv[1] == "--":
        # Keep --stdin independent. Isolated Python omits the script directory.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from conformance import check_example

        table = load(TABLE.read_text())
        for case in table["cases"]:
            raw = case.get("raw") or json.dumps(fixture(table, case), separators=(",", ":"))
            expected = answer(*case["expected"])
            check_example(sys.argv[2:], case["name"], raw, expected, respond)
        print(f"{len(table['cases'])} cases agree")
    else:
        unittest.main()


if __name__ == "__main__":
    main()
