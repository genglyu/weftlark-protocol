"""Check the two corpora without implementing the decision procedures."""

import unittest

from . import conformance as c


class LifecycleFixtures(unittest.TestCase):
    def test_extension_ports(self):
        ports = c.read("guides/extensions-ports.json")
        axis, pair = ports["axis"], ports["pair"]
        fields = set(c.read("profiles/runtime/capability-v1.json")["port"]) - {"schema"}
        for spec in (axis, pair):
            self.assertTrue(fields <= spec.keys())
            self.assertTrue(c.matches("ns", spec["period_ns"]))
        self.assertNotEqual(c._id(axis), c._id(pair))
        self.assertEqual({r["interface"] for r in pair["requires"].values()}, {axis["interface"]})
        self.assertEqual({r["station"] for r in pair["requires"].values()}, {1, 2})
        self.assertLess(int(axis["entry_ttl_ns"]), int(axis["continuous_ttl_ns"]))
        self.assertTrue({"member", "incarnation", "membership", "seq"} <= axis["request"].keys())

    def test_use(self):
        spec = c.read("profiles/execution/use-v1.json")
        reasons, reports = set(), set()
        for name, _, lines, answers in c.use_traces():
            with self.subTest(case=name):
                reply = answers[0]
                self.assertEqual(reply.keys(), spec["output"].keys())
                if reply["error"]:
                    self.assertEqual(reply["error"], "invalid_use")
                    self.assertTrue(all(reply[k] is None for k in ("first", "actual", "watch")))
                    continue
                data = c.load(lines[0])
                self.assertEqual(data.keys(), spec["input"].keys())
                self.assertEqual(data["intent"].keys(), spec["intent"].keys())
                self.assertEqual(len(data["watch"]), len(reply["watch"]))
                self.assertEqual(reply["actual"].keys(), spec["report"].keys())
                reports.add(reply["actual"]["reason"])
                for check, decision in zip([data["first"], *data["watch"]],
                                           [reply["first"], *reply["watch"]], strict=True):
                    self.assertEqual(check.keys(), spec["check"].keys())
                    for fact in check["facts"].values():
                        self.assertEqual(fact.keys(), spec["fact"].keys())
                    self.assertEqual(decision.keys(), spec["decision"].keys())
                    self.assertEqual(decision["verdict"] == "pass", decision["next_ns"] is not None)
                    self.assertIs(type(decision["open"]), bool)
                    reasons.add(decision["reason"])
        self.assertEqual(reasons, set().union(*spec["reasons"].values()))
        self.assertEqual(reports, set().union(*spec["write_reasons"].values()))

    def test_membership(self):
        spec = c.read("profiles/runtime/membership-v1.json")
        codes, operations = set(), set()
        for name, _, lines, answers in c.membership_traces():
            with self.subTest(case=name):
                reply = answers[0]
                self.assertEqual(spec["output"].keys(), reply.keys())
                if reply["error"]:
                    self.assertEqual(reply["error"], "invalid_membership")
                    self.assertTrue(all(v is None for k, v in reply.items() if k != "error"))
                    continue
                data = c.load(lines[0])
                self.assertEqual(spec["input"].keys(), data.keys())
                self.assertEqual(spec["scope"].keys(), data["scope"].keys())
                self.assertTrue(data["events"])
                for event, result in zip(data["events"], reply["results"], strict=True):
                    operations.add(event["op"])
                    self.assertEqual(event.keys(), spec["event"].keys() | spec["operations"][event["op"]].keys())
                    self.assertEqual(result.keys(), spec["result"].keys())
                    self.assertEqual(sorted(set(result["retired"])), result["retired"])
                    codes.add(result["code"])
                self.assertFalse(set(reply["active"]) & set(reply["retiring"]))
                self.assertTrue(set(reply["held"].values()) <= set(reply["active"] + reply["retiring"]))
        self.assertEqual(codes, set(spec["codes"]))
        self.assertEqual(operations, set(spec["operations"]))

    def test_strict_pose_boundary(self):
        # 0.02 + 2.4*t < 0.12, measured from the common lower bound.
        sample = c.read("profiles/execution/use-v1-cases.json")["sample"]
        end = int(sample["first"]["facts"]["heading"]["until_ns"])
        self.assertLess(24 * (end - 1), 10**9)
        self.assertGreaterEqual(24 * end, 10**9)
        self.assertLess(end, int(sample["intent"]["expires_ns"]))
