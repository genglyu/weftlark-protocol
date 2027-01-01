"""Validate the portable fixtures independently of any authoring implementation."""

import unittest

from . import conformance as c


class Deliveries(unittest.TestCase):
    def test_links_and_errors(self):
        spec = c.read("profiles/learning/authoring-v1.json")
        self.assertEqual(spec["part"], c.read("profiles/learning/learning-v1.json")["part"])
        errors = set()
        accepted = {}
        for name, _, lines, replies in c.authoring_traces():
            result = replies[0]
            self.assertEqual(set(spec["output"]), result.keys())
            if result["error"]:
                errors.add(result["error"])
                self.assertIsNone(result["proposal_id"])
                if name == "A-25":
                    with self.assertRaises(ValueError):
                        c.load(lines[0])
                continue
            d = c.load(lines[0])
            self.assertEqual(set(spec["input"]), d.keys())
            for key in ("offer", "proposal"):
                self.assertEqual(set(spec[key]), d[key].keys())
            p = d["proposal"]
            self.assertEqual(p["offer"], c._id(d["offer"]))
            self.assertEqual(d["current"], d["offer"]["parent"])
            self.assertEqual(result["proposal_id"], c._id(p))
            refs = {p["payload"], *p["tools"].values(), *p["knowledge"].values()}
            self.assertCountEqual(refs, d["inventory"])
            accepted[name] = result["proposal_id"]
        self.assertEqual(errors, set(spec["errors"]))
        self.assertEqual(accepted["A-01"], accepted["A-02"])
        self.assertNotEqual(accepted["A-01"], accepted["A-30"])
        self.assertEqual(len(accepted), 5)
