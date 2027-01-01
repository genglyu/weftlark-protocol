"""The grammar has no joint count, channel count or identifier-length ceiling."""

import unittest

from . import conformance as c


class Dimensions(unittest.TestCase):
    def test_distinct_spaces(self):
        widths = set()
        for name, _, lines, out in c.dimension_traces(c.read("base/suite.json")):
            profile = c.load(lines[2])
            obs = c.load(lines[7])
            m, n = len(profile["inputs"]), len(profile["axes"])
            self.assertEqual(len(obs["values"]), m)
            writes = [reply["write"] for reply in out if reply["write"] is not None]
            self.assertEqual(len(writes), 1, name)
            self.assertEqual(len(writes[0]["values"]), n)
            self.assertEqual(writes[0]["values"][-1], 19)
            self.assertEqual(out[6]["code"], "input_count")
            self.assertEqual(out[8]["code"], "axis_count")
            widths.add((m, n))
        self.assertTrue({(0, 1), (1, 52), (257, 1)} <= widths)

    def test_shape_does_not_depend_on_implementation_limits(self):
        self.assertTrue(c.matches("token", "motor." * 300))
        self.assertFalse(c.matches("token", "motor. bad"))
        self.assertTrue(c.matches("readings", []))
        self.assertFalse(c.matches("vector", []))
        self.assertTrue(c.matches("vector", [0] * 65537))
        self.assertFalse(c.matches("readings", [0] * 65536 + [True]))
        self.assertFalse(c.matches("axes", []))
