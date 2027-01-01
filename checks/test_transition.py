"""Check the portable transition corpus independently of any controller."""

import unittest

from . import conformance as c


class TransitionCases(unittest.TestCase):
    def test_covers_fields_and_every_diagnostic(self):
        spec = c.read("profiles/execution/transition-v1.json")
        errors, branches, names = set(), set(), set()
        for name, _, (line,), (out,) in c.transition_traces():
            self.assertNotIn(name, names)
            names.add(name)
            self.assertEqual(set(out), set(spec["output"]))
            if out["error"]:
                self.assertIsNone(out["decisions"])
                errors.add(out["error"])
                continue
            data = c.load(line)
            schema = "with_transfer" if "transfer" in data else "input"
            self.assertEqual(set(data), set(spec[schema]))
            self.assertEqual(set(data["intent"]), set(spec["intent"]))
            key = c._id(data["intent"])
            steps = data["checks"].copy()
            for step in data.get("transfer", []):
                self.assertEqual(set(step), set(spec["step"]))
                self.assertEqual(set(step["write"]), set(spec["write"]))
                steps.append(step["check"])
            for index, (step, decision) in enumerate(
                zip(steps, out["decisions"], strict=True)
            ):
                self.assertEqual(set(step), set(spec["check"]))
                self.assertIn(step["current"], (None, key))
                if step["reply"] is not None:
                    self.assertEqual(step["reply"]["intent"], key)
                    self.assertEqual(set(step["reply"]), set(spec["reply"]))
                if step["frame"] is not None:
                    self.assertEqual(set(step["frame"]), set(spec["frame"]))
                self.assertEqual(set(decision), set(spec["decision"]))
                branches.add((decision["state"], decision["reason"]))
                if index < len(steps) - 1:
                    offset = index - len(data["checks"]) + 1
                    expected = "keep" if offset < 0 else "offer" if not offset else "advance"
                    self.assertEqual(decision["state"], expected)
        self.assertEqual(errors, set(spec["errors"]))
        self.assertEqual(branches, {(k, r) for k, v in spec["reasons"].items() for r in v})

    def test_frozen_example_and_last_nanosecond(self):
        cases = {name: (line, out) for name, _, (line,), (out,) in c.transition_traces()}
        line, out = cases["TR-01"]
        trace = c.load(line)
        self.assertEqual(
            trace["checks"][0]["current"],
            "e4d6288e6ab048d2056b543ba16ef499707cb8f07d890060dac176dfdc8bc8a6",
        )
        self.assertEqual([x["state"] for x in out["decisions"]], ["keep", "keep", "offer"])
        trace["checks"][-1]["now_ns"] = "33"
        self.assertEqual(trace, c.load(cases["TR-34"][0]))
        self.assertEqual(cases["TR-34"][1]["decisions"][-1]["reason"], "transfer_late")
