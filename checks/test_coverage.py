"""Independent coverage calculation and JSONL comparison for ordered plans."""

import sys
import unittest
from pathlib import Path
from itertools import chain, product

if __package__:
    from . import conformance as c
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import conformance as c

P, F, U = "pass", "fail", "unknown"


def evaluate(raw):
    try:
        data = c.load(raw)
    except (ValueError, RecursionError):
        return None
    if type(data) is not dict or data.keys() != {"current", "checks", "retain", "rows"}:
        return None
    current, checks = data["current"], data["checks"]
    retain, rows = data["retain"], data["rows"]
    if type(retain) is not list or not retain or any(type(x) is not bool for x in retain):
        return None
    if current is not None and (type(current) is not int or not 0 <= current < len(retain)):
        return None
    if type(checks) is not list or not checks or type(rows) is not list:
        return None
    for row in chain(checks, rows):
        if (
            type(row) is not list
            or len(row) != len(retain)
            or any(x not in (P, F, U) for x in row)
        ):
            return None

    eligible = {j for j, column in enumerate(zip(*checks, strict=True)) if set(column) == {P}}
    kept = {j for j in eligible if retain[j]}

    def report(columns):
        choice = current if current in columns else min(columns, default=None)
        if choice is None or not rows:
            return dict(choice=choice, score=None)
        passes = [{i for i, row in enumerate(rows) if row[j] == P} for j in columns]
        score = dict(
            covered=sorted(set().union(*passes)),
            best=max(map(len, passes)),
            selected=[row[choice] for row in rows],
        )
        return dict(choice=choice, score=score)

    return dict(full=report(eligible), retained=report(kept))


def request(current, checks, retain, rows=()):
    return c.dump(dict(current=current, checks=checks, retain=retain, rows=rows))


def outcome(choice, covered=None, best=None, selected=None):
    score = None if covered is None else dict(covered=covered, best=best, selected=selected)
    return dict(choice=choice, score=score)


def examples():
    # Same union, different best single plan. Varying later evidence cannot change either choice.
    plans = (1, [[P, P, P]], [True, False, True])
    yield (
        request(*plans, [[P, P, F], [F, P, P]]),
        dict(full=outcome(1, [0, 1], 2, [P, P]), retained=outcome(0, [0, 1], 1, [P, F])),
    )
    yield request(*plans), dict(full=outcome(1), retained=outcome(0))
    yield (
        request(*plans, [[U, F, P], [F, U, P]]),
        dict(full=outcome(1, [0, 1], 2, [F, U]), retained=outcome(0, [0, 1], 2, [U, F])),
    )

    # Each of the first two plans can be dropped alone. Dropping both loses row 0.
    both = outcome(2, [0, 1], 1, [U, P])
    for a, b in ((False, True), (True, False), (False, False)):
        line = request(2, [[P, P, P]], [a, b, True], [[P, P, U], [U, F, P]])
        yield line, dict(full=both, retained=both if a or b else outcome(2, [1], 1, [U, P]))

    # Two apparent winners are unavailable. The remaining columns keep their original indices.
    checks = [[P, P, P, P], [U, F, P, P]]
    rows = [[P, P, P, U], [P, P, U, F], [P, P, F, U], [P, P, F, P]]
    yield (
        request(1, checks, [True, True, False, True], rows),
        dict(
            full=outcome(2, [0, 3], 1, [P, U, F, F]), retained=outcome(3, [3], 1, [U, F, U, P])
        ),
    )
    yield (
        request(None, [[P]], [False], [[U], [F]]),
        dict(full=outcome(0, [], 0, [U, F]), retained=outcome(None)),
    )
    yield request(0, [[U]], [True], [[P]]), dict(full=outcome(None), retained=outcome(None))
    zero = outcome(0, [0], 1, [P])
    yield (
        r'{"ro\u0077s":[["pa\u0073s"]],"retain":[true],"checks":[["pass"]],"current":-0}',
        dict(full=zero, retained=zero),
    )
    yield (
        request(512, [[P] * 513], [False] * 511 + [True, False], [[F] * 512 + [P]]),
        dict(full=outcome(512, [0], 1, [P]), retained=outcome(511, [], 0, [F])),
    )
    tall = outcome(1, list(range(513)), 513, [P] * 513)
    yield (
        request(0, [[P, P]] * 512 + [[F, P]], [True, True], [[U, P]] * 513),
        dict(full=tall, retained=tall),
    )


def invalid():
    raw = request(0, [[P, F]], [True, False], [[P, U]])
    data = c.load(raw)
    yield from ("[]", "null", raw[:-1], raw + "{}", raw[:-1] + ',"extra":true}')
    for key, value in data.items():
        yield c.dump({k: v for k, v in data.items() if k != key})
        yield raw[:-1] + f',"{key}":{c.dump(value)}}}'
        escaped = f"\\u{ord(key[0]):04x}{key[1:]}"
        yield raw[:-1] + f',"{escaped}":{c.dump(value)}}}'
    for value in (False, True, -1, 2, 2**64, 0.0, -0.0, "0", [], {}):
        yield c.dump({**data, "current": value})
    for token in ("1e0", "0E-2", "NaN"):
        yield raw.replace('"current":0', '"current":' + token)
    yield request(None, [[]], [], [[]])
    yield request(None, [[F]], [False], [["other"]])
    for value in (None, {}, [], [True], [True] * 3, [True, 0], [1, False], [True, "false"]):
        yield c.dump({**data, "retain": value})
    yield c.dump({**data, "checks": []})
    for key in ("checks", "rows"):
        for value in (None, {}, [P], [[]], [[P]], [[P, U], [F]], [[P, F, U]]):
            yield c.dump({**data, key: value})
        # Validate every cell, including a dropped column that already failed another check.
        for bad in ("other", "PASS", None, True, 0, [], {}):
            yield c.dump({**data, key: [[P, F], [P, bad]]})


def exhaustive():
    # Two columns permit an independent ordered scan. Freeze the winners before scoring.
    pair = tuple(product((P, F, U), repeat=2))
    masks = tuple(product((False, True), repeat=2))

    def expected(indices, rows):
        if not indices:
            return outcome(None)
        if not rows:
            return outcome(indices[0])
        covered = [i for i, row in enumerate(rows) if any(row[j] == P for j in indices)]
        best = max(sum(row[j] == P for row in rows) for j in indices)
        return outcome(indices[0], covered, best, [row[indices[0]] for row in rows])

    for n_checks, n_rows in ((1, 2), (2, 1)):
        tables = product(pair, repeat=n_checks)
        for current, checks, mask in product((None, 0, 1), tables, masks):
            order = (1, 0) if current == 1 else (0, 1)
            allowed = [j for j in order if all(row[j] == P for row in checks)]
            kept = [j for j in allowed if mask[j]]
            for rows in chain([()], product(pair, repeat=n_rows)):
                yield (
                    request(current, checks, mask, rows),
                    dict(full=expected(allowed, rows), retained=expected(kept, rows)),
                )


class TestCoverage(unittest.TestCase):
    def test_examples(self):
        for raw, expected in examples():
            self.assertEqual(evaluate(raw), expected, raw)

    def test_invalid(self):
        for raw in invalid():
            self.assertIsNone(evaluate(raw), raw)

    def test_two_columns(self):
        for raw, expected in exhaustive():
            self.assertEqual(evaluate(raw), expected, raw)


if __name__ == "__main__":
    if sys.argv[1:] == ["--emit"]:
        print(next(examples())[0])
    elif len(sys.argv) > 2 and sys.argv[1] == "--":
        cases = chain(examples(), ((raw, None) for raw in invalid()), exhaustive())
        inputs, answers = zip(*cases, strict=True)
        c.check(sys.argv[2:], inputs, answers, timeout=30, offline=True)
        print(f"Coverage: {len(inputs)} comparisons agree")
    else:
        unittest.main()
