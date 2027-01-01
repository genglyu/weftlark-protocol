"""Independent decision comparison for the DISCRIMINATION.md calculation."""

import itertools
import json
import subprocess
import sys
import unittest


def evaluate(raw):
    def require(condition):
        if not condition:
            raise ValueError("invalid discrimination example")

    def unique(items):
        obj = dict(items)
        require(len(obj) == len(items))
        return obj

    def shape(box):
        require(type(box) is list and box)
        for interval in box:
            require(type(interval) is list and len(interval) == 2)
            lo, hi = interval
            require(type(lo) is int and type(hi) is int and -(2**31) <= lo <= hi < 2**31)
        return len(box)

    def intersects(a, b):
        return all(max(x[0], y[0]) <= min(x[1], y[1]) for x, y in zip(a, b))

    try:
        data = json.loads(raw, object_pairs_hook=unique)
        require(type(data) is dict and set(data) == {"rows", "reading"})
        rows, reading = data["rows"], data["reading"]
        width = shape(reading)
        require(type(rows) is list and rows)
        for row in rows:
            require(type(row) is list and len(row) == 2)
            require(row[0] in ("pass", "fail", "unknown") and shape(row[1]) == width)
    except (ValueError, RecursionError, TypeError):
        return None

    verdicts = {v for v, _ in rows}
    if "unknown" in verdicts:
        preview = "unresolved"
    elif len(verdicts) == 1:
        preview = "common_" + rows[0][0]
    else:
        passes = [box for v, box in rows if v == "pass"]
        fails = [box for v, box in rows if v == "fail"]
        preview = "overlap" if any(intersects(a, b) for a in passes for b in fails) else "separated"

    kept = [v for v, box in rows if intersects(box, reading)]
    condition = "conflict" if not kept else kept[0] if len(set(kept)) == 1 else "unknown"
    return dict(preview=preview, remaining=len(kept), condition=condition)


def cases():
    boxes = [[[99, 101], [2, 4]], [[99, 101], [7, 9]]]
    rows = [["pass", boxes[0]], ["fail", boxes[1]]]
    for v in ([2, 4], [4, 7], [5, 6], [7, 9]):
        yield json.dumps(dict(rows=rows, reading=[[100, 100], v]))
    for x in (None, [], {}, [[1, 0]], [[0, True]], [[-1, 0.0]], [[0, 2**31]], [[0, 1, 1]]):
        yield json.dumps(dict(rows=[["pass", x]], reading=x))
    yield '{"rows":[],"reading":[[0,1]]}'
    yield '{"rows":[["pass",[[0,1]]]],"reading":[[0,1]],"reading":[[0,1]]}'
    yield '{"rows":[["pass",[[0,1]]]],"reading":[[0,1]],"extra":0}'
    yield '{"rows":[["pass",[[0,1]]]],"reading":[[0,1],[0,1]]}'
    yield '{"rows":[["pass",[[0,1]]],["fail",[[0,1],[0,1]]]],"reading":[[0,1]]}'
    yield '{"rows":[["other",[[0,1]]]],"reading":[[0,1]]}'
    yield '{"rows":[["pass",[[0,1]]]],"reading":[[-0,1e0]]}'
    wide = [[-(2**31), 2**31 - 1]] * 513
    yield json.dumps(dict(rows=[["pass", wide], ["pass", wide]], reading=wide))
    ranges = [[-3, -2], [-2, 0], [0, 0], [1, 1], [-2, 2]]
    for grades in itertools.product(("pass", "fail", "unknown"), repeat=2):
        for a, b, r in itertools.product(ranges, repeat=3):
            yield json.dumps(dict(rows=[[grades[0], [a]], [grades[1], [b]]], reading=[r]))


class TestDiscrimination(unittest.TestCase):
    def test_measurement_not_prediction(self):
        answers = [evaluate(line) for line in itertools.islice(cases(), 4)]
        self.assertEqual([v["remaining"] for v in answers], [1, 2, 0, 1])
        self.assertEqual([v["condition"] for v in answers], ["pass", "unknown", "conflict", "fail"])
        self.assertTrue(all(v["preview"] == "separated" for v in answers))

    def test_integer_sets(self):
        for raw in cases():
            out = evaluate(raw)
            if out is None:
                continue
            row = json.loads(raw)
            if len(row["reading"]) != 1:
                continue

            def points(box):
                return set(range(box[0][0], box[0][1] + 1))

            rows = [(v, points(box)) for v, box in row["rows"]]
            observed = points(row["reading"])
            kept = {v for v, possible in rows if observed & possible}
            self.assertEqual(
                out["condition"],
                "conflict" if not kept else next(iter(kept)) if len(kept) == 1 else "unknown",
            )
            (x, a), (y, b) = rows
            expected = (
                "unresolved"
                if "unknown" in (x, y)
                else "common_" + x
                if x == y
                else "overlap"
                if a & b
                else "separated"
            )
            self.assertEqual(out["preview"], expected)

    def test_invalid(self):
        for raw in list(cases())[4:18]:
            self.assertIsNone(evaluate(raw))


if __name__ == "__main__":
    if sys.argv[1:2] != ["--"]:
        unittest.main()
    else:
        lines = list(cases())
        read = subprocess.run(
            sys.argv[2:], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True
        )
        answers = read.stdout.splitlines()
        if len(answers) != len(lines):
            raise ValueError("wrong response count")
        for line, answer in zip(lines, answers):
            expected = json.dumps(evaluate(line), sort_keys=True)
            if json.dumps(json.loads(answer), sort_keys=True) != expected:
                raise ValueError((line, expected, answer))
        print(f"Discrimination: {len(lines)} comparisons agree")
