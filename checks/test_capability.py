"""Check the shape and identity of the recorded answers, without a solver."""

import unittest

from . import conformance as c


class CapabilityFixtures(unittest.TestCase):
    def test_port_files(self):
        fields = set(c.read("profiles/runtime/capability-v1.json")["port"]) - {"schema"}
        example = c.read("profiles/runtime/capability-v1-optical-ports.json")
        ports = example["ports"]
        self.assertEqual(example["capability"], "1")
        self.assertEqual(len(set(c._id(p) for p in ports.values())), len(ports))
        for item in ports.values():
            self.assertTrue(fields <= item.keys())
            self.assertEqual(item["clock"], "fixed")
            self.assertEqual(item["tick_ns"], "2000000")
            self.assertTrue(set(item.get("requires", {}).values()) <= ports.keys())
            channels = item.get("channels", [])
            self.assertEqual(len({ch["name"] for ch in channels}), len(channels))
            if item["role"] == "observation":
                self.assertIn("empty", item)
                self.assertEqual(item["unavailable"], "veto")
                for ch in channels:
                    self.assertEqual(len(ch["origin_mm"]), 3)
                    self.assertEqual(sum(x*x for x in ch["axis"]), 1)
        self.assertEqual(ports["array"]["channels"][1], ports["centre"]["channels"][0])
        self.assertTrue(ports["pair"]["atomic"])
        self.assertEqual(ports["memory"]["selection"], "exact")
        self.assertEqual(ports["catch"]["assessment"]["depth_um"], [29000, 34000])

    def test_coverage_and_links(self):
        spec = c.read("profiles/runtime/capability-v1.json")
        failures, reasons, ids = set(), set(), {}
        for name, desc, lines, replies in c.capability_traces():
            with self.subTest(case=name):
                result = replies[0]
                self.assertEqual(set(spec["output"]), result.keys())
                reasons.update(result["reasons"])
                if result["error"]:
                    failures.add(result["error"])
                    self.assertIsNone(result["plan"])
                    self.assertIsNone(result["plan_id"])
                    if desc == "Duplicate nested field":
                        with self.assertRaises(ValueError):
                            c.load(lines[0])
                    continue
                data = c.load(lines[0])
                plan = result["plan"]
                ids[name] = result["plan_id"]
                self.assertEqual(set(spec["input"]), data.keys())
                self.assertEqual(set(spec["scope"]), data["scope"].keys())
                self.assertEqual(set(spec["plan"]), plan.keys())
                self.assertEqual(plan["scope"], c._id(data["scope"]))
                self.assertEqual(plan["goal"], c._id(data["goal"]))
                self.assertEqual(c._id(plan), ids[name])
                pending = [data["goal"]]
                costs, ends = [], []
                for step in plan["steps"]:
                    self.assertEqual(set(spec["step"]), step.keys())
                    key = step["provider"]
                    offer, check = data["offers"][key], data["checks"][key]
                    need = pending.pop()
                    self.assertEqual(set(spec["need"]), need.keys())
                    self.assertEqual(set(spec["port"]), need["port"].keys())
                    self.assertEqual(set(spec["offer"]), offer.keys())
                    self.assertEqual(set(spec["check"]), check.keys())
                    self.assertEqual(offer["port"], need["port"])
                    self.assertIn(offer["kind"], need["kinds"])
                    self.assertEqual(step["offer"], c._id({"id": key, "offer": offer}))
                    self.assertEqual(step["offer"], check["offer"])
                    self.assertEqual(step["proof"], c._id(check))
                    self.assertEqual(check["scope"], plan["scope"])
                    self.assertEqual(offer["selection"], check["selection"])
                    costs.append(int(offer["delay_ns"]))
                    ends.append(int(check["until_ns"]))
                    for slot in sorted(offer["requires"], reverse=True):
                        pending.append(offer["requires"][slot])
                self.assertFalse(pending)
                self.assertEqual(str(sum(costs)), plan["delay_ns"])
                self.assertEqual(str(min(ends)), plan["until_ns"])
        self.assertEqual(failures, set(spec["errors"]))
        self.assertEqual(reasons, set(spec["reasons"]))
        self.assertEqual(ids["CAP-01"], ids["CAP-02"])
        self.assertEqual(ids["CAP-01"], ids["CAP-04"])
        self.assertNotEqual(ids["CAP-01"], ids["CAP-05"])
