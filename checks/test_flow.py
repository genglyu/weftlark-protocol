"""Check the informative flow guide against the independent wire and case files."""

import json
import re
import unittest

from . import conformance


ROOT = conformance.ROOT
GUIDE = (ROOT / "guides/flow.md").read_text(encoding="utf-8")


class FlowTests(unittest.TestCase):
    def test_each_operation_has_exactly_one_origin(self):
        rows = re.findall(r"^\| `(\w+)` \| `(\w+)` \|", GUIDE, re.M)
        operations = conformance.read("base/wire.json")["operations"]
        self.assertCountEqual(rows, [(op, spec[0]) for op, spec in operations.items()])

    def test_same_advice_can_become_unusable(self):
        cases = {name: (list(map(json.loads, lines)), replies)
                 for name, _, lines, replies in conformance.traces()
                 if name in ("C2-01", "C3-01")}
        advice = []
        for name, writes, result in (("C2-01", ["3", "53"], "success"),
                                     ("C3-01", ["3"], "unknown")):
            self.assertIn(f"`{name}`", GUIDE)
            events, replies = cases[name]
            index = next(i for i, e in enumerate(events) if e["op"] == "advise")
            advice.append(events[index])
            self.assertEqual(advice[-1]["at_ns"], "50")
            self.assertEqual(replies[index]["code"], "ok" if name == "C2-01" else "wrong_phase")
            self.assertEqual([e["at_ns"] for e, r in zip(events, replies) if r["write"]], writes)
            self.assertEqual((replies[-1]["phase"], replies[-1]["outcome"]), ("closed", result))
        self.assertEqual(*advice)

    def test_cited_files_and_examples_exist(self):
        for page in ("guides/flow.md", "guides/programs.md", "research/program-sources.md", "examples/cooperation/joint.md"):
            for path in re.findall(r"\]\(([^)#]+)", (ROOT / page).read_text(encoding="utf-8")):
                if not path.startswith("https://"):
                    self.assertTrue(((ROOT / page).parent / path).is_file(), (page, path))
        names = {row[0] for traces in (conformance.traces, conformance.membership_traces)
                 for row in traces()}
        cited = set(re.findall(r"`([A-Z][A-Z0-9]*-[0-9]+)`", GUIDE))
        self.assertIn("MEM-01", cited)
        self.assertFalse(cited - names)

    def test_shared_trigger_requires_a_different_port(self):
        ports = conformance.read("examples/cooperation/joint-ports.json")
        shared, separate = ports["common"], ports["separate"]
        self.assertEqual(shared["interface"], separate["interface"])
        self.assertNotEqual(shared["result"], separate["result"])
        self.assertNotEqual(conformance._id(shared), conformance._id(separate))
        for port in (shared, separate, *ports["conditions"].values()):
            self.assertTrue(set(conformance.read("profiles/runtime/capability-v1.json")["port"]) - {"schema"} <= port.keys())
        self.assertEqual(ports["exit"]["members"]["time.observer"], "retired_input")
        self.assertEqual(ports["exit"]["claims"]["site"], "physical_clear")
