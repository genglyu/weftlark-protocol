"""Independent comparison of retained outcomes and credit for first successes."""

import sys
import unittest
from pathlib import Path
from itertools import chain, product

if __package__:
    from . import conformance as c
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import conformance as c

P, F, U = GRADES = ("pass", "fail", "unknown")


def valid_row(row):
    return type(row) is list and bool(row) and all(x in GRADES for x in row)


def evaluate(raw):
    try:
        data = c.load(raw)
    except (ValueError, RecursionError):
        return None
    if type(data) is not dict or data.keys() != {"initial", "rounds"}:
        return None
    if not valid_row(data["initial"]) or type(data["rounds"]) is not list:
        return None

    # Keep every retained row, including those with no credit.
    history, reports = [data["initial"]], []
    for step in data["rounds"]:
        if type(step) is not dict or step.keys() != {"candidate", "check", "kept"}:
            return None
        row = step["candidate"]
        if not valid_row(row) or len(row) != len(history[-1]):
            return None
        if step["check"] not in GRADES or type(step["kept"]) is not bool:
            return None

        report = counts()
        for i, (before, after) in enumerate(zip(history[-1], row, strict=True)):
            if U in (before, after):
                report["unknown"] += 1
            elif before == P and after == F:
                report["lost"] += 1
            elif before == F and after == P:
                past = {earlier[i] for earlier in history}
                key = "restored" if P in past else "unknown" if U in past else "first"
                report[key] += 1
        if step["kept"]:
            history.append(row)
            if step["check"] == P and report["lost"] == report["unknown"] == 0:
                report["credit"] = report["first"]
        reports.append(report)
    return dict(rounds=reports, current=history[-1])


def counts(*, first=0, restored=0, lost=0, unknown=0, credit=0):
    return dict(first=first, restored=restored, lost=lost, unknown=unknown, credit=credit)


def trial(candidate, check=P, kept=True):
    return dict(candidate=candidate, check=check, kept=kept)


def request(initial, *rounds):
    return c.dump(dict(initial=initial, rounds=rounds))


def examples():
    # A rejected gain is still available. Losing it later cannot earn it again.
    gain = trial([P, P])
    yield (
        request([F, P], trial([P, P], kept=False), gain, trial([F, P]), gain),
        dict(
            rounds=[counts(first=1), counts(first=1, credit=1), counts(lost=1), counts(restored=1)],
            current=[P, P],
        ),
    )
    yield request([U, P, F]), dict(rounds=[], current=[U, P, F])
    yield (
        r'{"rounds":[{"kept":true,"ch\u0065ck":"pass","candidate":["pa\u0073s"]}],"initial":["fail"]}',
        dict(rounds=[counts(first=1, credit=1)], current=[P]),
    )
    # A simultaneous loss blocks credit for both gains. A known restoration can
    # coexist with an unrelated first success in a subsequent clean round.
    yield (
        request([P, F, F, F], trial([F, P, P, F]), trial([P, P, P, P])),
        dict(
            rounds=[counts(first=2, lost=1), counts(first=1, restored=1, credit=1)],
            current=[P, P, P, P],
        ),
    )
    # A pass in retained history settles restoration even across an unknown gap.
    # Without that pass the second column cannot be called a first success.
    yield (
        request([P, U, F], trial([U, F, F]), trial([F, F, F]), trial([P, P, P])),
        dict(
            rounds=[counts(unknown=2), counts(unknown=1), counts(restored=1, unknown=1, first=1)],
            current=[P, P, P],
        ),
    )
    for check in (F, U):
        # A kept pass enters history even if the additional check failed or was unknown.
        yield (
            request([F], trial([P], check), trial([F]), trial([P]), trial([U], kept=False)),
            dict(
                rounds=[counts(first=1), counts(lost=1), counts(restored=1), counts(unknown=1)],
                current=[P],
            ),
        )
    yield (
        request([F] * 513, trial([P] * 513), trial([P] * 512 + [F], kept=False)),
        dict(rounds=[counts(first=513, credit=513), counts(lost=1)], current=[P] * 513),
    )
    yield (
        request([P], *([trial([F])] * 512), trial([P])),
        dict(rounds=[counts(lost=1)] + [counts()] * 511 + [counts(restored=1)], current=[P]),
    )


def invalid():
    # Mutate a rejected round after a valid prefix. Every field still matters.
    step = trial([P, U], F, False)
    data = dict(initial=[F, P], rounds=[trial([F, F]), step])
    raw = c.dump(data)
    yield from ("[]", "null", raw[:-1], raw + "{}", request([]))
    for obj in (data, step):
        encoded = c.dump(obj)
        yield raw.replace(encoded, encoded[:-1] + ',"credit":1}')
        for key, value in obj.items():
            missing = {k: v for k, v in obj.items() if k != key}
            yield raw.replace(encoded, c.dump(missing))
            for duplicate in (key, f"\\u{ord(key[0]):04x}{key[1:]}"):
                repeated = encoded[:-1] + f',"{duplicate}":{c.dump(value)}}}'
                yield raw.replace(encoded, repeated)
    for bad in (None, P, {}, True, 0):
        yield c.dump(dict(data, rounds=bad))
        yield request([F], bad)
        yield request(bad)
        yield request([F], trial(bad))
    for bad in ([], [F], [F, P, U]):
        yield request([F, F], trial([P, F]), trial(bad, kept=False))
    for bad in ("PASS", "other", "", None, True, 0, [], {}):
        yield request([F, bad])
        yield request([F, F], trial([F, bad], kept=False))
        yield request([F], trial([P], bad, False))
    for bad in (None, 0, 1, 0.0, "true", "false", [], {}):
        yield request([F], trial([P], P, bad))


def exhaustive():
    # Compute expected counts independently as differences of sets of column indices.
    def indices(row, grade):
        return {i for i, value in enumerate(row) if value == grade}

    for width, length in ((1, 3), (2, 2)):
        rows = list(product(GRADES, repeat=width))
        steps = [trial(*step) for step in product(rows, GRADES, (False, True))]
        for initial, rounds in product(rows, product(steps, repeat=length)):
            current = initial
            passed = ever = indices(current, P)
            missing = gaps = indices(current, U)
            reports = []
            for step in rounds:
                row = step["candidate"]
                new, absent = indices(row, P), indices(row, U)
                gained = new - passed - missing
                lost = passed - new - absent
                first = gained - ever - gaps
                unknown = missing | absent | ((gained & gaps) - ever)
                clean = step["kept"] and step["check"] == P and not (lost or unknown)
                reports.append(
                    counts(
                        first=len(first),
                        restored=len(gained & ever),
                        lost=len(lost),
                        unknown=len(unknown),
                        credit=len(first) if clean else 0,
                    )
                )
                if step["kept"]:
                    current, passed, missing = row, new, absent
                    ever, gaps = ever | passed, gaps | missing
            yield request(initial, *rounds), dict(rounds=reports, current=list(current))


class TestAchievement(unittest.TestCase):
    def test_examples(self):
        for raw, expected in examples():
            self.assertEqual(evaluate(raw), expected, raw)

    def test_invalid(self):
        for raw in invalid():
            self.assertIsNone(evaluate(raw), raw)

    def test_short_histories(self):
        for raw, expected in exhaustive():
            actual = evaluate(raw)
            self.assertEqual(actual, expected, raw)
            total = sum(step["credit"] for step in actual["rounds"])
            self.assertLessEqual(total, c.load(raw)["initial"].count(F), raw)


if __name__ == "__main__":
    if sys.argv[1:] == ["--emit"]:
        print(next(examples())[0])
    elif len(sys.argv) > 2 and sys.argv[1] == "--":
        cases = chain(examples(), ((raw, None) for raw in invalid()), exhaustive())
        inputs, answers = zip(*cases, strict=True)
        c.check(sys.argv[2:], inputs, answers, timeout=30, offline=True)
        print(f"Achievement: {len(inputs)} comparisons agree")
    else:
        unittest.main()
