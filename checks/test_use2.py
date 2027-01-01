"""Check the portable Use 2 corpus without embedding its decision procedure."""

import json
import sys
import unittest

from . import conformance as c


class Use2Fixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {
            name: (inputs[0], replies[0]) for name, _, inputs, replies in c.use2_traces()
        }

    def case(self, name):
        line, reply = self.cases[name]
        return c.load(line), reply

    def test_shapes_and_reasons(self):
        spec = c.read("profiles/execution/use-v2.json")
        reasons, reports = set(), set()
        for name, (line, output) in self.cases.items():
            with self.subTest(case=name):
                self.assertEqual(output.keys(), spec["output"].keys())
                if output["error"]:
                    self.assertEqual(
                        output, dict(error="invalid_use", first=None, actual=None, watch=None)
                    )
                    continue
                data = c.load(line)
                self.assertEqual(data.keys(), spec["input"].keys())
                intent = data["intent"]
                self.assertEqual(intent.keys(), spec["intent"].keys())
                self.assertEqual(intent["use"], "2")
                self.assertIn("authority", intent["guards"])
                for guard in intent["guards"].values():
                    self.assertEqual(guard.keys(), spec["guard"].keys())
                self.assertEqual(output["actual"].keys(), spec["report"].keys())
                reports.add(output["actual"]["reason"])
                for check, decision in zip(
                    [data["first"], *data["watch"]],
                    [output["first"], *output["watch"]],
                    strict=True,
                ):
                    self.assertEqual(check.keys(), spec["check"].keys())
                    self.assertLessEqual(check["coverage"].keys(), intent["guards"].keys())
                    for evidence in check["coverage"].values():
                        self.assertEqual(evidence.keys(), spec["coverage"].keys())
                        self.assertRegex(evidence["seal"], r"^[a-f0-9]{64}$")
                    self.assertEqual(decision.keys(), spec["decision"].keys())
                    self.assertIs(type(decision["open"]), bool)
                    self.assertEqual(
                        decision["verdict"] == "pass", decision["next_ns"] is not None
                    )
                    reason = decision["reason"]
                    if reason.startswith("guard_"):
                        self.assertIn(decision["condition"], intent["guards"])
                    reasons.add(reason)
        self.assertEqual(reasons, set().union(*spec["reasons"].values()))
        self.assertEqual(reports, set().union(*spec["write_reasons"].values()))

    def test_seals_and_swaps(self):
        base, _ = self.case("USE2-01")
        pin = c._id(base["intent"])
        self.assertEqual(
            pin, "a0d48acbb75b2496e1267b90ff8fc096820ac045400ed56165db97a91efd3b81"
        )
        self.assertEqual(base["actual"]["intent"], pin)
        for observation in [base["first"], *base["watch"]]:
            self.assertEqual(observation["current"], pin)
            for guard, evidence in observation["coverage"].items():
                self.assertEqual(evidence["seal"], c._id({"guard": guard, "intent": pin}))
        original = base["first"]["coverage"]
        swapped, _ = self.case("USE2-27")
        self.assertEqual(
            swapped["first"]["coverage"]["clock"]["seal"], original["authority"]["seal"]
        )
        replaced, _ = self.case("USE2-29")
        self.assertNotEqual(replaced["first"]["current"], pin)
        self.assertEqual(replaced["first"]["coverage"]["authority"], original["authority"])
        self.assertNotEqual(replaced["first"]["coverage"]["clock"], original["clock"])

    def test_interval_witnesses(self):
        def values(indices, field):
            return [
                int(self.case(name)[0]["first"]["coverage"]["clock"][field]) for name in indices
            ]

        self.assertEqual(values(("USE2-20", "USE2-01", "USE2-21"), "through_ns"), [49, 50, 51])
        self.assertEqual(
            values(("USE2-04", "USE2-05", "USE2-01"), "protected_until_ns"), [59, 60, 61]
        )
        self.assertEqual(
            values(("USE2-79", "USE2-78"), "protected_until_ns"), [2**53 + 11, 2**53 + 12]
        )
        early, reply = self.case("USE2-05")
        self.assertEqual(early["actual"]["at_ns"], "55")
        self.assertEqual(reply["actual"], dict(state="written", reason="denied"))
        _, lost = self.case("USE2-45")
        self.assertEqual(
            [watch["reason"] for watch in lost["watch"]], ["guard_lost", "inactive"]
        )

    def test_strict_negative_fixtures(self):
        ordinary, _ = self.case("USE2-81")
        self.assertEqual(ordinary.keys(), c.read("profiles/execution/use-v1.json")["input"].keys())
        self.assertNotIn("guards", ordinary["intent"])
        self.assertNotIn("coverage", ordinary["first"])
        omitted, _ = self.case("USE2-101")
        self.assertNotIn("seal", omitted["first"]["coverage"]["authority"])
        with self.assertRaisesRegex(ValueError, "duplicate field"):
            self.case("USE2-112")

    def test_offline_comparison_keeps_json_types_and_ignores_key_order(self):
        line, output = self.cases["USE2-01"]

        def check(actual):
            command = [
                sys.executable,
                "-B",
                "-c",
                "import sys; sys.stdin.read(); print(sys.argv[1])",
                json.dumps(actual, sort_keys=True),
            ]
            c.check(command, [line], [output], timeout=5, offline=True)

        check(output)
        with self.assertRaisesRegex(ValueError, "step 1"):
            check(dict(output, first=dict(output["first"], open=1)))
