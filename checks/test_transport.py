"""Independent receiver expectations for the serial SDK integration example."""
import json
from pathlib import Path
import unittest


class Transport(unittest.TestCase):
    def test_serial_device(self):
        rows = json.loads((Path(__file__).resolve().parents[1] / "guides/transport-cases.json").read_text())
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        self.assertEqual({r["id"] for r in rows}, {
            "serial", "busy", "duplicates", "origin", "unknown", "late", "rejected", "barrier", "before"})
        mismatches = {"old_" + f for f in ("binding", "epoch", "resource", "task", "generation", "seq")}
        seen = set()
        for row in rows:
            sent = pending = 0
            retired = False
            report = "none"
            for event in row["events"]:
                seen.add(event)
                if event == "dispatch":
                    if not pending and not retired:
                        sent += 1
                        pending = sent
                        report = "pending"
                elif event == "retire":
                    retired = True
                elif event in ("written", "unwritten", "unknown"):
                    if pending:
                        retired |= event != "written"
                        report = event
                        if event != "unknown":
                            pending = 0
                else:
                    self.assertIn(event, {"ack"} | mismatches)
            self.assertEqual([sent, pending, retired, report], row["expected"], row["id"])
        self.assertTrue(mismatches <= seen)
