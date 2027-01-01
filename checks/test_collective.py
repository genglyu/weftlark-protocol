"""Check the public Collective 1 vectors without using an implementation."""

import unittest

from . import conformance as c


class CollectiveCases(unittest.TestCase):
    def test_profiles_and_negative_controls(self):
        spec = c.read("profiles/learning/collective-v1.json")
        self.assertEqual(spec["base"], c.WIRE["version"])
        self.assertEqual(spec["learning"], c.read("profiles/learning/learning-v1.json")["learning"])
        errors, accepted = set(), set()
        for case, _, lines, replies in c.collective_traces():
            self.assertEqual((len(lines), len(replies)), (1, 1))
            result = replies[0]
            self.assertEqual(result.keys(), set(spec["output"]))
            if result["error"]:
                self.assertIsNone(result["accepted"])
                errors.add(result["error"])
            else:
                accepted.add(case)
                record = c.load(lines[0])
                self.assertEqual(record.keys(), set(spec["input"]))
                self.assertEqual(c._id(record["decision"]["selection"]), result["accepted"])
        self.assertEqual(accepted, set(c.read("profiles/learning/collective-v1-cases.json")["accepted"]))
        self.assertTrue(set(spec["errors"]) <= errors)

    def test_every_successful_link(self):
        spec = c.read("profiles/learning/collective-v1.json")
        for _case, _, lines, replies in c.collective_traces():
            if replies[0]["error"]:
                continue
            v = c.load(lines[0])
            ctx = c._id(v["context"])
            for field in ("context", "unit", "method"):
                self.assertEqual(v[field].keys(), set(spec[field]))
            d = v["decision"]
            self.assertEqual(c._id(d["base"]), d["candidate"]["parent"])
            self.assertEqual(c._id(d["history"][-1]), d["selection"]["previous"])
            self.assertEqual(c._id(d["candidate"]), d["selection"]["release_id"])
            self.assertEqual(c._id(v["method"]), d["change"]["method"])
            self.assertEqual(c._id(d["change"]), d["review"]["change"])
            self.assertEqual(c._id(d["review"]), d["selection"]["review"])
            for key, unit in (("candidate", "unit"), ("base", "base_unit")):
                self.assertEqual(c._id(v[unit]), d[key]["artifacts"][d["change"]["part"]])
                self.assertEqual(v[unit]["context"], ctx)
            for o, s in zip(v["origins"], v["method"]["sources"], strict=True):
                self.assertEqual(c._id(o), s["origin"])
                self.assertEqual(c._id(o["release"]), o["selection"]["release_id"])
                self.assertEqual(c._id(o["unit"]), o["release"]["artifacts"]["memory"])
                self.assertEqual(c._id(o["context"]), o["unit"]["context"])
            refs = list(d["change"]["practice"])
            for trial in d["review"]["trials"]:
                refs.extend([trial["before"], trial["after"]])
            for entry, evidence in zip(refs, v["evidence"], strict=True):
                self.assertEqual(entry["evidence"], c._id(evidence))
                self.assertEqual(evidence["context"], ctx)
                self.assertEqual(entry["run"], evidence["run"])
                self.assertEqual(evidence["joint"] is not None, bool(v["context"]["members"]))

    def test_fixture_isolation(self):
        inputs = {k: c.load(x[0]) for k, _, x, _ in c.collective_traces() if k != "G-11"}
        a, b = inputs["G-02"], inputs["G-03"]
        self.assertEqual(a["unit"]["portable"], b["unit"]["portable"])
        self.assertNotEqual(a["unit"]["context"], b["unit"]["context"])
        self.assertEqual(
            inputs["G-05"]["method"]["resolve"],
            {"entry": c._id(inputs["G-05"]["origins"][0]["selection"])},
        )
        self.assertNotIn("gate", inputs["G-07"]["unit"]["portable"])
        self.assertEqual(len(inputs["G-09"]["unit"]["portable"]), 3)
        for k in ("G-27", "G-28", "G-29", "G-37", "G-40"):
            d = inputs[k]["decision"]
            self.assertEqual(c._id(d["change"]), d["review"]["change"])
            self.assertEqual(c._id(d["review"]), d["selection"]["review"])
