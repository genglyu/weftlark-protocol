"""Independent Recovery 1 replay and portable conformance cases."""
import hashlib
import json
from pathlib import Path
import re
import sys
import unittest


def load(raw):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate key")
        return obj

    def reject(_):
        raise ValueError("non-integer")

    return json.loads(raw, object_pairs_hook=unique, parse_float=reject, parse_constant=reject)


def H(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def answer(next_, reason, attempt=None, run=None, goal=None, exit_=None):
    return dict(next=next_, reason=reason, attempt=attempt, run=run, goal=goal, exit=exit_)


def review(packet):
    def require(ok):
        if not ok:
            raise ValueError("invalid")

    def fields(obj, names):
        require(type(obj) is dict and obj.keys() == set(names.split()))

    def digest(v):
        return type(v) is str and re.fullmatch(r"[0-9a-f]{64}", v) is not None

    def positive(v):
        return type(v) is int and 1 <= v < 2**32

    def ns(v):
        require(type(v) is str and re.fullmatch(r"0|[1-9][0-9]{0,18}", v) is not None)
        n = int(v)
        require(n < 2**63)
        return n

    def grade(v):
        require(type(v) is str and v in ("pass", "fail", "unknown"))

    def proof(v):
        require(digest(v) and v not in seen)
        seen.add(v)

    try:
        fields(packet, "contract events")
        contract, events = packet["contract"], packet["events"]
        fields(contract, "recovery mission start_ns deadline_ns limit")
        require(contract["recovery"] == "1" and digest(contract["mission"]))
        start, deadline = ns(contract["start_ns"]), ns(contract["deadline_ns"])
        limit = contract["limit"]
        require(start < deadline and positive(limit) and type(events) is list)
        task = run = H(contract)
        attempt = 1
        last = attempt_start = start
        sample = None
        actual = effect = goal = assessment_goal = history = exit_ = "unknown"
        verified = violated = False
        assessed = False
        last_proof = None
        seen = set()
        result = answer("wait", "initial", attempt, run, goal, exit_)

        def status(now):
            if violated:
                return "stop", "violation"
            if verified:
                return "done", "verified"
            if now >= deadline:
                return "stop", "deadline"
            if history != "pass":
                return "observe", "history"
            if assessment_goal != "fail":
                return "observe", "goal"
            if actual != "pass":
                return "observe", "execution"
            if effect != "fail":
                return "observe", "effect"
            if exit_ != "pass":
                return "hold", "outstanding"
            if attempt >= limit:
                return "stop", "budget"
            return "plan", "unmet"

        for e in events:
            require(type(e) is dict and "op" in e)
            op = e["op"]
            require(op in ("assess", "select", "violation"))
            require("at_ns" in e)
            now = ns(e["at_ns"])
            require(now > last)
            if op == "assess":
                fields(e, "op task run attempt at_ns sample_ns proof actual effect goal history exit")
                require(e["task"] == task and e["run"] == run and
                        positive(e["attempt"]) and e["attempt"] == attempt)
                stamp = ns(e["sample_ns"])
                require(attempt_start < stamp <= now and (sample is None or stamp > sample))
                proof(e["proof"])
                for k in ("actual", "effect", "goal", "history", "exit"):
                    grade(e[k])
                require(actual == "unknown" or actual == e["actual"])
                require(effect == "unknown" or effect == e["effect"])
                require(exit_ != "pass" or e["exit"] == "pass")
                if verified and not violated and e["history"] != "fail":
                    require(e["goal"] == "pass" and e["history"] == "pass")
                actual, effect = e["actual"], e["effect"]
                assessment_goal, history, exit_ = e["goal"], e["history"], e["exit"]
                sample = stamp
                assessed = True
                violated = violated or history == "fail"
                verified = verified or (assessment_goal == history == "pass" and stamp < deadline)
                goal = "fail" if violated else "pass" if verified else "unknown"
                # A current unmet goal is distinct from a permanently violated mission.
                result = answer(*status(now), attempt, run, goal, exit_)
            elif op == "violation":
                fields(e, "op task attempt at_ns proof")
                require(e["task"] == task and positive(e["attempt"]) and e["attempt"] <= attempt)
                proof(e["proof"])
                violated = True
                goal = "fail"
                result = answer(*status(now), attempt, run, goal, exit_)
            else:
                fields(e, "op at_ns plan current identity entry coverage authority")
                plan = e["plan"]
                fields(plan, "task run attempt after origin method route hypotheses snapshot sample_ns until_ns need_ns")
                require(plan["task"] == task and plan["run"] == run and
                        positive(plan["attempt"]) and plan["attempt"] == attempt and assessed)
                require(digest(plan["after"]) and plan["origin"] in ("planned", "procedure"))
                require(digest(plan["method"]) and digest(plan["route"]) and
                        (plan["hypotheses"] is None or digest(plan["hypotheses"])))
                proof(plan["snapshot"])
                stamp, until, need = ns(plan["sample_ns"]), ns(plan["until_ns"]), ns(plan["need_ns"])
                require(stamp < until and stamp <= now and need > 0)
                require(e["current"] is None or digest(e["current"]))
                for k in ("identity", "entry", "coverage", "authority"):
                    grade(e[k])
                state, reason = status(now)
                if state != "plan":
                    pass
                elif plan["after"] != last_proof or e["current"] != H(plan):
                    state, reason = "discard", "stale"
                elif stamp <= last or now >= until:
                    state, reason = "observe", "snapshot"
                elif e["authority"] != "pass":
                    state, reason = "hold", "authority"
                elif e["identity"] != "pass":
                    state, reason = "observe", "identity"
                elif e["entry"] != "pass":
                    state, reason = "observe", "entry"
                elif e["coverage"] != "pass":
                    state, reason = "review", "alternatives"
                elif need >= deadline - now:
                    state, reason = "stop", "reserve"
                else:
                    state, reason = "prepare", "selected"
                    attempt += 1
                    run = H(plan)
                    attempt_start = now
                    sample = None
                    actual = effect = assessment_goal = history = exit_ = "unknown"
                    assessed = False
                result = answer(state, reason, attempt, run, goal, exit_)
            if op == "assess":
                last_proof = e["proof"]
            last = now
        return result
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return answer("invalid", "invalid_recovery")


def respond(raw):
    try:
        return review(load(raw))
    except (ValueError, TypeError, OverflowError, RecursionError):
        return answer("invalid", "invalid_recovery")


TABLE = (Path(__file__).resolve().parents[1] / "profiles/execution/recovery-v1-cases.json")


class RecoveryTests(unittest.TestCase):
    def test_cases(self):
        cases = load(TABLE.read_text())["cases"]
        self.assertGreaterEqual(len(cases), 30)
        self.assertEqual(len({c["name"] for c in cases}), len(cases))
        for c in cases:
            with self.subTest(case=c["name"]):
                raw = c.get("raw") or json.dumps(c["packet"])
                self.assertEqual(json.dumps(respond(raw), sort_keys=True),
                                 json.dumps(c["expected"], sort_keys=True))

    def test_strict_json(self):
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

        cases = load(TABLE.read_text())["cases"]
        for c in cases:
            raw = c.get("raw") or json.dumps(c["packet"], separators=(",", ":"))
            check_example(sys.argv[2:], c["name"], raw, c["expected"], respond)
        print(f"{len(cases)} cases agree")
    else:
        unittest.main()


if __name__ == "__main__":
    main()
