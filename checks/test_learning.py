"""Check content links in the independent learning fixtures."""

import unittest

from . import conformance as c


class LearningCases(unittest.TestCase):
    def test_history_and_references(self):
        spec = c.read("profiles/learning/learning-v1.json")
        accepted = []
        errors = set()
        for name, _, lines, replies in c.learning_traces():
            data = c.load(lines[0])
            reply = replies[0]
            self.assertEqual(set(spec["input"]), data.keys())
            self.assertEqual(set(spec["output"]), reply.keys())
            if reply["error"]:
                errors.add(reply["error"])
                self.assertIsNone(reply["accepted"])
            else:
                selection = data["selection"]
                self.assertEqual(data["history"], accepted)
                self.assertEqual(c._id(selection), reply["accepted"])
                if accepted:
                    self.assertEqual(selection["previous"], c._id(accepted[-1]))
                if name == "M-02":
                    self.assertEqual(c._id(data["base"]), accepted[0]["release_id"])
                    self.assertEqual(c._id(data["candidate"]), selection["release_id"])
                    self.assertEqual(c._id(data["review"]), selection["review"])
                    self.assertEqual(c._id(data["change"]), data["review"]["change"])
                accepted.append(selection)
        self.assertEqual([s["action"] for s in accepted], ["seed", "promote", "rollback"])
        self.assertEqual(accepted[0]["release_id"], accepted[-1]["release_id"])
        self.assertNotEqual(c._id(accepted[0]), c._id(accepted[-1]))
        self.assertEqual(errors, set(spec["errors"]))

    def test_counterexamples_preserve_links_until_intended_check(self):
        for name, _, lines, _ in c.learning_traces():
            if name in {"M-04", "M-05", "M-06", "M-12", "M-13"}:
                data = c.load(lines[0])
                self.assertEqual(c._id(data["candidate"]), data["change"]["candidate"])
                self.assertEqual(c._id(data["change"]), data["review"]["change"])
                self.assertEqual(c._id(data["review"]), data["selection"]["review"])
