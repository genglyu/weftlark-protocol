"""Verify fixture links without introducing a reference decision algorithm."""

import unittest

from . import conformance as c


class ForecastCases(unittest.TestCase):
    def test_question_identity_and_error_coverage(self):
        spec = c.read("profiles/planning/forecast-v1.json")
        errors = set()
        stages = set()
        for name, _, lines, replies in c.forecast_traces():
            reply = replies[0]
            self.assertEqual(set(reply), set(spec["output"]))
            if reply["error"] is not None:
                errors.add(reply["error"])
                self.assertIsNone(reply["stage"])
                self.assertIsNone(reply["hint"])
                continue
            stages.add(reply["stage"])
            data = c.load(lines[0])
            self.assertEqual(set(data), set(spec["input"]))
            self.assertEqual(set(data["query"]), set(spec["query"]))
            self.assertEqual(set(data["reply"]), set(spec["reply"]))
            self.assertEqual(data["current"], c._id(data["query"]))
            self.assertEqual(data["current"], data["reply"]["query"])
            self.assertEqual(data["reply"]["choice"], reply["hint"])
            if name == "F-01":
                self.assertEqual(
                    data["current"],
                    "39d76934a5032824f12baa70ca4b69dad2cf070267e28d42528afc6db3cf2536",
                )
        self.assertEqual(errors, set(spec["errors"]))
        self.assertEqual(stages, {"plan", "review"})

    def test_old_condition_cannot_relabel_predictions(self):
        _, _, lines, _ = list(c.forecast_traces())[-1]
        data = c.load(lines[0])
        self.assertNotEqual(c._id(data["query"]), data["reply"]["query"])
