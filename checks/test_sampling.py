"""Corpus integrity for Sampling 1. No controller or timing implementation."""

import unittest

from . import conformance as c


class SamplingCases(unittest.TestCase):
    def test_records_and_diagnostics(self):
        spec = c.read("profiles/execution/sampling-v1.json")
        errors, states, reasons = set(), set(), set()
        for name, _, (line,), (out,) in c.sampling_traces():
            self.assertEqual(set(out), set(spec["output"]))
            if out["error"]:
                self.assertIsNone(out["state"])
                self.assertIsNone(out["reason"])
                errors.add(out["error"])
                continue
            packet = c.load(line)
            intent = packet["intent"]
            self.assertEqual(set(packet), set(spec["input"]))
            self.assertEqual(set(intent), set(spec["intent"]))
            self.assertEqual(set(intent["estimate"]), set(spec["estimate"]))
            self.assertEqual(packet["current"], c._id(intent))
            if packet["frame"] is not None:
                self.assertEqual(set(packet["frame"]), set(spec["frame"]))
                self.assertEqual(packet["frame"]["intent"], packet["current"])
            states.add(out["state"])
            if out["reason"] is not None:
                reasons.add(out["reason"])
            self.assertEqual(bool(out["reason"]), out["state"] == "fallback")
            if name == "SAMP-01":
                self.assertEqual(
                    packet["current"],
                    "f975214e7b142a9f033eaf208fa1ede77221446f019488a59702fcfcb4f5cbb5",
                )
        self.assertEqual(errors, set(spec["errors"]))
        for field, found in (("state", states), ("reason", reasons)):
            self.assertEqual(found, set(spec["output"][field].split("|")) - {"null"})

    def test_one_timing_boundary_at_a_time(self):
        cases = {name: (line, out) for name, _, (line,), (out,) in c.sampling_traces()}
        packet = c.load(cases["SAMP-01"][0])
        self.assertEqual(cases["SAMP-01"][1]["state"], "used")
        self.assertEqual(cases["SAMP-02"][1]["state"], "available")
        self.assertEqual(packet, c.load(cases["SAMP-02"][0]) | {"used": True})
        self.assertEqual(cases["SAMP-15"][1]["reason"], "decision_late")
        self.assertEqual(cases["SAMP-16"][1]["reason"], "effect_late")
