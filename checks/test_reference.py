"""Portable checks for the human and machine views, with optional Draft 2020-12 validation."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

if __package__:
    from . import conformance as c
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import conformance as c
if __package__ and "." in __package__:
    from .. import reference as ref
else:
    import reference as ref

try:
    from jsonschema import Draft202012Validator
except ImportError:
    Draft202012Validator = None


class ReferenceTests(unittest.TestCase):
    def test_tracked_files_are_current(self):
        ref.check()
        with tempfile.TemporaryDirectory() as tmp, patch.object(ref, "ROOT", Path(tmp)):
            for name, value in ref.files().items():
                (Path(tmp) / name).write_bytes(value.encode())
            (Path(tmp) / "catalog.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "catalog.json"):
                ref.check()

    def test_example_locators_and_all_original_lines(self):
        ops, cases = ref.examples()
        self.assertEqual(ops.keys(), c.WIRE["operations"].keys())
        for name, op in ops.items():
            address = op["example"]
            step = cases[address["case"]]["steps"][address["step"] - 1]
            event = c.load(step["line"])
            self.assertEqual((event["op"], event.get("by", "local")), (name, op["role"]))
            self.assertEqual(op["fields"].keys(), event.keys())
            self.assertTrue(step["expected"]["ok"])
        for key, _, inputs, replies in c.traces():
            steps = cases[key]["steps"]
            self.assertEqual(inputs, [s["line"] for s in steps])
            self.assertEqual(replies, [s["expected"] for s in steps])

    def test_cli_preserves_negative_cases_and_rejects_unknown_ids(self):
        def query(*args):
            return subprocess.run([sys.executable, "-B", str(c.ROOT / "reference.py"), *args],
                                  capture_output=True, check=False)

        raw = query("--case", "W-02")
        self.assertEqual(raw.returncode, 0, raw.stderr)
        lines = [s["line"] for s in c.load(raw.stdout)["steps"]]
        self.assertIn("not JSON", lines)
        self.assertTrue(any("[1.0]" in line for line in lines))
        self.assertEqual(c.load(query("--operation", "commit").stdout)["role"], "writer")
        for args in [("--operation", "approve"), ("--case", "../SPEC.md"), ("--case", "")]:
            result = query(*args)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")

    def test_agent_index_targets_exist(self):
        for name in ("llms.txt", "AGENTS.md", "reference/OPERATIONS.md"):
            path = c.ROOT / name
            for target in re.findall(r"\]\(([^)#]+)", path.read_text(encoding="utf-8")):
                if "://" not in target:
                    self.assertTrue((path.parent / target).exists(), (name, target))


@unittest.skipUnless(Draft202012Validator, "optional jsonschema validation (required in CI)")
class SchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def validator(kind):
            doc = c.read(f"reference/{kind}.schema.json")
            Draft202012Validator.check_schema(doc)
            return Draft202012Validator(doc)

        cls.event, cls.reply = validator("event"), validator("reply")

    def test_corpus_shapes_and_lexical_limits(self):
        float_line = c.dump(c.read("base/suite.json")["frames"]["float"])
        for key, _, inputs, replies in c.traces():
            for n, (line, result) in enumerate(zip(inputs, replies, strict=True), 1):
                self.reply.validate(result)
                try:
                    parsed = c.load(line)
                except ValueError:  # malformed or duplicate keys, before schema validation
                    self.assertEqual(result["code"], "invalid_event")
                    continue
                # JSON Schema integer includes 1.0. Weftlark requires integer literals.
                if line == float_line:
                    self.assertFalse(c.valid_input(parsed))
                    self.assertTrue(self.event.is_valid(parsed))
                    continue
                self.assertEqual(self.event.is_valid(parsed), c.valid_input(parsed), (key, n))

    def test_bounds_closed_objects_and_role_semantics(self):
        tick = {"v": c.WIRE["version"], "op": "tick", "resource": "R", "by": "platform"}
        for ns in ("0", "1", str(10**18), str(2**63 - 1), str(2**63), "9"*19, "00",
                   "01", "", "1\n", "+1", "1.0", "１", -1, True):
            record = dict(tick, at_ns=ns)
            self.assertEqual(self.event.is_valid(record), c.valid_input(record), ns)
        event = dict(tick, at_ns="1")
        self.assertTrue(self.event.is_valid(dict(event, by="advisor")))
        for changes in ({"by": "nobody"}, {"resource": "R\n"}, {"extra": 1}, {"op": "other"}):
            self.assertFalse(self.event.is_valid(event | changes), changes)
        result = next(c.traces())[3][4]
        for changes in ({"unrecognized": True}, {"ok": 1}, {"write": {}},
                        {"write": dict(result["write"], values=[])}):
            self.assertFalse(self.reply.is_valid(result | changes))


if __name__ == "__main__":
    unittest.main()
