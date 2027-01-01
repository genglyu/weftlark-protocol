"""Consistency checks for the published fixtures, independent of any control library."""

import hashlib
import json
import unittest

from . import conformance as c


def canonical_id(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


class LockCases(unittest.TestCase):
    def test_versions_and_error_coverage(self):
        spec = c.read("profiles/runtime/lock-v1.json")
        self.assertEqual(
            (spec["base"], spec["scope"]), (c.WIRE["version"], c.read("profiles/runtime/scope-v1.json")["scope"])
        )
        codes = set()
        for _, _, lines, results in c.lock_traces():
            self.assertEqual((len(lines), len(results)), (1, 1))
            reply = results[0]
            self.assertEqual(reply.keys(), set(spec["output"]))
            if reply["error"]:
                codes.add(reply["error"])
                self.assertIsNone(reply["release_id"])
                self.assertIsNone(reply["binding_id"])
        self.assertEqual(codes, set(spec["errors"]))

    def test_known_digests_and_lineage(self):
        actual = {}
        for name, _, lines, results in c.lock_traces():
            reply = results[0]
            if reply["error"] is not None:
                continue
            data = c.load(lines[0])
            release, binding = data["release"], data["binding"]
            self.assertTrue(c.valid_input(binding["configure"]))
            self.assertEqual(canonical_id(release), reply["release_id"])
            self.assertEqual(canonical_id(binding), reply["binding_id"])
            self.assertEqual(data["installed"], release["artifacts"] | binding["artifacts"])
            actual[name] = data
        root, move, child = (actual[k] for k in ("L-01", "L-02", "L-03"))
        self.assertEqual(root["release"], move["release"])
        self.assertNotEqual(root["pin"], move["pin"])
        self.assertEqual(child["release"]["parent"], root["binding"]["release_id"])
        self.assertNotEqual(root["binding"]["release_id"], child["binding"]["release_id"])
        self.assertEqual(root, actual["L-28"])
        self.assertEqual(root, actual["L-29"])

    def test_duplicate_is_present_in_raw_record(self):
        line = next(lines[0] for name, _, lines, _ in c.lock_traces() if name == "L-27")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            c.load(line)
