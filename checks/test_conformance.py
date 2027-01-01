"""Check the checker without embedding a reference implementation."""

import json
import sys
import unittest
from pathlib import Path

if __package__:
    from . import conformance as c
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import conformance as c


class RunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {k: (ins, outs) for k, _, ins, outs in c.traces()}

    def test_minimum_case_set(self):
        for group, count in enumerate((4, 5, 7, 5), 1):
            for i in range(1, count + 1):
                self.assertIn(f"C{group}-{i:02d}", self.cases)
        self.assertTrue(any(r["write"] for r in self.cases["C1-01"][1]))
        self.assertEqual(self.cases["C1-01"][1][-1]["outcome"], "success")

    def test_scope_preserves_the_base_trace_and_labels_rejections(self):
        cases = {k: (ins, outs) for k, _, ins, outs in c.scoped_traces()}
        spec = c.read("profiles/runtime/scope-v1-cases.json")
        for case in spec["cases"]:
            inputs, outputs = cases[case["id"]]
            original, expected = self.cases[case["base"]]
            self.assertEqual(len(inputs), len(original) + len(case["before"]))
            self.assertEqual([r["result"] for r in outputs if r["error"] is None], expected)
            for r in outputs:
                self.assertEqual(r["run"], spec["receiver"]["run"])
                self.assertEqual(r["world"], spec["receiver"]["world"])
                if r["error"] is not None:
                    self.assertIsNone(r["result"])

    def test_matched_pair_uses_the_same_advice(self):
        def reply(name):
            return [line for line in self.cases[name][0] if c.load(line)["op"] == "advise"]

        self.assertEqual(len(reply("C2-01")), 1)
        self.assertEqual(reply("C2-01"), reply("C3-01"))

    def run_capture(self, mutate):
        inputs, expected = self.cases["C1-01"]
        actual = json.loads(json.dumps(expected))
        mutate(actual)
        command = [
            sys.executable,
            "-B",
            "-c",
            "import sys;sys.stdin.read();print(sys.argv[1])",
            "\n".join(c.dump(row) for row in actual),
        ]
        c.check(command, inputs, expected, timeout=5)

    def test_exact_capture(self):
        self.run_capture(lambda rows: None)

    def test_reject_everything_is_detected(self):
        def reject(rows):
            for row in rows:
                row.update(ok=False, code="wrong_phase", write=None)

        with self.assertRaisesRegex(ValueError, "step 1"):
            self.run_capture(reject)

    def test_write_required_and_only_once(self):
        def omit(rows):
            rows[4]["write"] = None

        def extra(rows):
            rows[5]["write"] = rows[4]["write"]

        for change in (omit, extra):
            with self.assertRaisesRegex(ValueError, "step"):
                self.run_capture(change)

    def test_strict_result_types_and_length(self):
        def type_confusion(rows):
            rows[0]["ok"] = 1

        def truncate(rows):
            rows.pop()

        for change in (type_confusion, truncate):
            with self.assertRaises(ValueError):
                self.run_capture(change)

    def test_offline_examples_preserve_types_and_one_reply_per_line(self):
        expected = {"attempt": 1, "remaining": 1}

        def compare(output, reference=expected):
            command = [
                sys.executable, "-B", "-c",
                "import sys; sys.stdin.read(); print(sys.argv[1])", output,
            ]
            c.check_example(command, "initial", "{}", expected, lambda _: reference)

        compare('{"remaining":1,"attempt":1}')
        for reply in (
            '{"attempt":true,"remaining":1}',
            '{"attempt":1.0,"remaining":1}',
            '{"attempt":1,"remaining":0,"remaining":1}',
            '{"attempt":1,\n"remaining":1}',
            c.dump(expected) + "\n",
        ):
            with self.subTest(reply=reply), self.assertRaisesRegex(ValueError, "initial"):
                compare(reply)
        with self.assertRaisesRegex(ValueError, "reference"):
            compare(c.dump(expected), dict(expected, attempt=True))

    def test_json_lines_delimiters(self):
        rows = ['"a\u2028b"', 'null']
        for separator in ("\n", "\r\n", "\r", "\v", "\x1e", "\u2028"):
            command = [
                sys.executable, "-IB", "-c",
                "import sys; sys.stdin.buffer.read(); sys.stdout.buffer.write(bytes.fromhex(sys.argv[1]))",
                separator.join(rows).encode().hex(),
            ]
            with self.subTest(separator=separator):
                if separator in ("\n", "\r\n"):
                    c.check(command, rows, ["a\u2028b", None], timeout=5, offline=True)
                else:
                    with self.assertRaises(ValueError):
                        c.check(command, rows, ["a\u2028b", None], timeout=5, offline=True)

    def test_boundaries(self):
        self.assertTrue(c.matches("ns", str(2**63 - 1)))
        for value in [0, "00", "-1", "1\n", str(2**63)]:
            self.assertFalse(c.matches("ns", value))
        with self.assertRaises(ValueError):
            c.load('{"x":0, "x":1}')
        for field in ("target", "delay"):
            obj = c.load(self.cases["C1-01"][0][0])
            obj[field] = 1
            self.assertFalse(c.valid_input(obj))


if __name__ == "__main__":
    unittest.main()
