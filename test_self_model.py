"""Independent finite-set oracle and JSONL comparison for the self-model example."""

import json
import subprocess
import sys
import unittest
from itertools import chain, product

P, F, U = "pass", "fail", "unknown"
MAX = 2**32 - 1


def require(condition):
    if not condition:
        raise ValueError("invalid self-model example")


def unique(items):
    obj = dict(items)
    require(len(obj) == len(items))
    return obj


def answer(decision, remaining, action=None, view=None, worst=None):
    return dict(decision=decision, action=action, view=view, remaining=remaining, worst=worst)


def evaluate(raw):
    def numbers(xs):
        return type(xs) is list and xs and all(type(x) is int and 0 <= x <= MAX for x in xs)

    try:
        data = json.loads(raw, object_pairs_hook=unique)
        require(type(data) is dict and set(data) == {"rows", "views", "complete", "observed"})
        rows, views = data["rows"], data["views"]
        complete, observed = data["complete"], data["observed"]
        require(type(complete) is bool and type(rows) is list and rows)
        for row in rows:
            require(type(row) is list and row and len(row) == len(rows[0]))
            require(all(g in (P, F, U) for g in row))
        require(type(views) is list)
        reports = []
        for view in views:
            require(type(view) is list and len(view) == len(rows))
            support = {}
            for i, readings in enumerate(view):
                require(numbers(readings) and len(set(readings)) == len(readings))
                for reading in readings:
                    support.setdefault(reading, set()).add(i)
            reports.append(support)
        if observed is not None:
            require(numbers(observed) and len(observed) == 2 and observed[0] < len(views))
    except (ValueError, RecursionError):
        return None

    worlds = set(range(len(rows)))
    passes = [{i for i in worlds if col[i] == P} for col in zip(*rows)]
    excluded = {i for i in worlds if complete and set(rows[i]) == {F}}

    def decide(group):
        if not group:
            return answer("conflict", 0)
        for j, covers in enumerate(passes):
            if group <= covers:
                return answer("common", len(group), j)
        return answer("excluded" if group <= excluded else U, len(group))

    def score(group):
        return len(group) if decide(group)["decision"] == U else 0

    if observed is not None:
        return decide(reports[observed[0]].get(observed[1], set()))
    result = decide(worlds)
    if result["decision"] == U and reports:
        worst, index = min((max(map(score, r.values())), i) for i, r in enumerate(reports))
        if worst < len(worlds):
            result.update(view=index, worst=worst)
    return result


def request(rows, views=(), observed=None, complete=True):
    return json.dumps(dict(rows=rows, views=views, observed=observed, complete=complete))


def examples():
    # Every pair shares an action, yet no action covers all three worlds.
    nt = [[P, P, F], [P, F, P], [F, P, P]]
    views = [[[0], [0], [0, 1]], [[0, 1], [1, 2], [0, 2]], [[0], [1], [2]]]
    yield request(nt), answer(U, 3)
    yield request(nt, views), answer(U, 3, view=1, worst=0)
    for code, column in enumerate([1, 0, 2]):
        yield request(nt, views, [1, code]), answer("common", 2, column)
    yield request(nt, views, [0, 0]), answer(U, 3)
    yield request(nt, views, [2, MAX]), answer("conflict", 0)
    yield request([[P, P], [P, P]], complete=False), answer("common", 2, 0)
    yield request([[F, F]]), answer("excluded", 1)
    yield request([[F, F]], complete=False), answer(U, 1)
    yield request([[F, U]]), answer(U, 1)
    yield request([[F, U], [U, F]]), answer(U, 2)
    yield request([[U, P], [F, P]]), answer("common", 2, 1)
    yield request([[P], [F]], [[[0, 1], [1, 2]]]), answer(U, 2)
    # The two views have equal largest groups but only the second groups the failures.
    views = [[[0], [7], [0]], [[7], [7], [MAX]]]
    yield request([[F], [F], [U]], views), answer(U, 3, view=1, worst=1)
    yield request([[F], [F], [U]], views, [0, 0]), answer(U, 2)
    yield request([[F], [F], [U]], views, complete=False), answer(U, 3, view=0, worst=2)
    yield request([[P]], [[[0]]], [0, 0]).replace("0", "-0"), answer("common", 1, 0)
    yield request([[F] * 512 + [P]]), answer("common", 1, 512)
    yield request([[U]] * 513, [[[i] for i in range(513)]]), answer(U, 513, view=0, worst=1)
    yield request([[P]], [[[MAX]]] * 513, [512, MAX]), answer("common", 1, 0)
    yield request([[F]], [[list(range(513))]], [0, 512]), answer("excluded", 1)


def invalid():
    raw = request([[P]], [[[0]]], [0, 0])
    data = json.loads(raw)
    yield from ("[]", "null", raw[:-1], raw + "{}", raw[:-1] + ',"extra":true}')
    yield raw[:-1] + ',"ro\\u0077s":[["pass"]]}'
    yield raw.replace("[[0]]", "[[0,-0]]")
    yield request([[P]], [[[0]], [[]]], [0, 0])
    for key, value in data.items():
        yield json.dumps({k: v for k, v in data.items() if k != key})
        yield raw[:-1] + f',"{key}":{json.dumps(value)}}}'
    for key, values in {
        "rows": [None, [], [[]], [P], [[P], [F, P]], [["other"]], [[None]], [[True]]],
        "views": [None, {}, [[]], [[[1], [2]]], [[[]]], [[1]], [[[1, 1]]]],
        "observed": [False, {}, [], [0], [0, 0, 0], [1, 0]],
        "complete": [None, 1, 0, "true"],
    }.items():
        for value in values:
            yield json.dumps({**data, key: value})
    for report, index, code in (("x", 0, 0), (0, "x", 0), (0, 0, "x")):
        template = request([[P]], [[[report]]], [index, code])
        for token in ("-1", str(MAX + 1), "true", "null", '"0"', "0.0", "-0.0", "0e0", "NaN"):
            yield template.replace('"x"', token)


def families():
    # Exhaust all ternary tables and nonempty binary report sets for these two shapes.
    for n, m in ((2, 2), (3, 1)):
        tables = product(product((P, F, U), repeat=m), repeat=n)
        sensors = product(([0], [1], [0, 1]), repeat=n)
        for rows, sensor, complete in product(tables, sensors, (True, False)):
            views = [sensor] if n == 2 else [sensor, [[0], [0], [1]]]
            observations = [None, *product(range(len(views)), range(3))]
            yield [request(rows, views, obs, complete) for obs in observations]


class TestSelfModel(unittest.TestCase):
    def test_examples(self):
        for line, expected in examples():
            self.assertEqual(evaluate(line), expected, line)

    def test_invalid(self):
        for line in invalid():
            self.assertIsNone(evaluate(line), line)

    def test_predictions_against_observations(self):
        for lines in families():
            plan, *results = map(evaluate, lines)
            self.assertTrue(all(r["view"] is None and r["worst"] is None for r in results))
            costs = [r["remaining"] if r["decision"] == U else 0 for r in results]
            scores = [max(costs[i:i + 3]) for i in range(0, len(costs), 3)]
            best = min(scores)
            pick = plan["decision"] == U and best < plan["remaining"]
            self.assertEqual(plan["view"], scores.index(best) if pick else None, lines[0])
            self.assertEqual(plan["worst"], best if pick else None, lines[0])


if __name__ == "__main__":
    if sys.argv[1:2] != ["--"]:
        unittest.main()
    else:
        lines = [*(line for line, _ in examples()), *invalid(), *chain.from_iterable(families())]
        proc = subprocess.run(
            sys.argv[2:], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True
        )
        answers = proc.stdout.splitlines()
        if len(answers) != len(lines):
            raise ValueError("wrong response count", len(answers), len(lines))
        for line, out in zip(lines, answers):
            expected = evaluate(line)
            received = json.loads(out, object_pairs_hook=unique)
            if json.dumps(received, sort_keys=True) != json.dumps(expected, sort_keys=True):
                raise ValueError(line, expected, out)
        print(f"Self-model: {len(lines)} comparisons agree")
