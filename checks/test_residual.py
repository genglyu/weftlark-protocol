"""Check the hand-written fixture coverage independently of any comparator."""

import unittest

from . import conformance as c


class ResidualCases(unittest.TestCase):
    def test_versions_and_verdicts(self):
        spec = c.read("profiles/execution/residual-v1.json")
        states, reasons, errors = set(), set(), set()
        for name, _, (line,), (out,) in c.residual_traces():
            self.assertEqual(set(out), set(spec["output"]))
            if out["error"]:
                self.assertIsNone(out["state"])
                self.assertIsNone(out["reason"])
                errors.add(out["error"])
                continue
            packet = c.load(line)
            self.assertEqual(set(packet), set(spec["input"]))
            for kind in ("prediction", "write", "frame"):
                part = packet[kind]
                if part is None:
                    continue
                self.assertEqual(set(part), set(spec[kind]))
                for band in part.get("bands") or []:
                    self.assertEqual(set(band), set(spec["band"]))
            self.assertEqual(packet["current"], c._id(packet["prediction"]))
            if packet["write"]:
                self.assertEqual(packet["write"]["prediction"], packet["current"])
            if name == "RSD-01":
                self.assertEqual(
                    packet["current"],
                    "7786e5fd237b3a8a448ad02d56e5be0727c04b84519837941fa309d5a319ba2f",
                )
            states.add(out["state"])
            if out["reason"]:
                reasons.add(out["reason"])
            self.assertEqual(bool(out["reason"]), out["state"] in ("pending", "inconclusive"))
        self.assertEqual(errors, set(spec["errors"]))
        for key, found in (("state", states), ("reason", reasons)):
            self.assertEqual(found, set(spec["output"][key].split("|")) - {"null"})

    def test_only_the_observation_changes(self):
        fixtures = list(c.residual_traces())
        base = c.load(fixtures[0][2][0])
        for i, state in ((0, "consistent"), (5, "contradicted"), (8, "inconclusive")):
            _, _, (line,), (out,) = fixtures[i]
            self.assertEqual(base, c.load(line) | {"frame": base["frame"]})
            self.assertEqual(out["state"], state)
