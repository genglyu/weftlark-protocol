"""Synthetic exchange records and fixed answers, independent of the adapter."""

import copy
import hashlib
import sys
import unittest
from pathlib import Path
from typing import NamedTuple

if __package__:
    from . import conformance as c
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import conformance as c


class Case(NamedTuple):
    name: str
    pin: str
    line: str
    expected: dict


U32 = 2**32 - 1
NS = 2**63 - 1


def fixture(schedule, subjects, *, candidates=8, limit=7, cpu=6):
    """Schedule entries give a predecessor, measured CPU per learner, and links."""
    rounds = []
    for i, groups in enumerate(schedule, 1):
        inputs = {
            s: dict(context=c._id([s, "new" if i >= 3 else "old"]), batch=c._id([s, i]))
            for s in subjects
        }
        roster = {}
        for g, (parent, _, links) in groups.items():
            roster[g] = {"from": parent, "links": {s: links.get(s, []) for s in subjects}}
        rounds.append(dict(inputs=inputs, groups=roster))
    plan = dict(recipe=c._id("wrist"), candidates=candidates, bytes=limit,
                cpu_ns=str(cpu), rounds=rounds)
    pin = c._id(plan)
    steps = []
    for i, groups in enumerate(schedule, 1):
        row = {}
        for g, (parent, cost, links) in groups.items():
            prev = {} if parent is None else steps[-1][parent]
            row[g] = {}
            for s in subjects:
                on = c._id(dict(plan=pin, round=i, group=g, subject=s))
                # A and B emit the same two bytes. C changes after the swap.
                # Repeated states likewise cannot identify a particular run.
                payload = b"10" if s != "C" else (b"10000" if i < 3 else b"1000000")
                if limit == 0:
                    payload = b""
                mail = {
                    sender: dict(run=prev[sender]["run"], packet=prev[sender]["packet"])
                    for sender in reversed(links.get(s, []))
                }
                row[g][s] = dict(
                    on=on, input=rounds[i-1]["inputs"][s].copy(), run=c._id(["run", on]),
                    state=c._id(["state", s]), packet=hashlib.sha256(payload).hexdigest(),
                    parent=dict(run=prev[s]["run"], state=prev[s]["state"]) if prev else None,
                    mail=mail, candidates=candidates, bytes=len(payload), cpu_ns=str(cost),
                )
        steps.append(row)
    return dict(plan=plan, steps=steps)


def exchange():
    # Deliberately choose reverse object order. Only the sender arrays are ordered.
    all_peers = dict(A=["B", "C"], B=["A", "C"], C=["A", "B"])
    schedule = [
        dict(talk=(None, 2, {}), solo=(None, 1, {})),
        dict(talk=("talk", 3, all_peers), solo=("solo", 1, {})),
        dict(talk=("talk", 5, dict(A=["B", "C"], B=["C"])),
             solo=("solo", 1, {}), pause=("talk", 4, {})),
        dict(talk=("talk", 6, dict(B=["A", "C"], C=["A", "B"])),
             stop=("pause", 4, {}), solo=("solo", 1, {}), resume=("pause", 5, dict(A=["C"]))),
    ]
    return fixture(schedule, ["C", "B", "A"])


def total(steps, messages, size, cpu, **last):
    return dict(steps=steps, messages=messages, bytes=size, cpu_ns=str(cpu), last_delivery=last)


def accepted():
    base = exchange()
    pin = c._id(base["plan"])
    # Manual ledger. First two shared rounds cost 15 ns and deliver 18 bytes.
    # Continuing adds 12 + 13 bytes. Resuming after a pause adds 7 bytes.
    answer = dict(error=None, totals=dict(
        solo=total(12, 0, 0, 12, A=None, B=None, C=None),
        stop=total(12, 6, 18, 39, A=2, B=2, C=2),
        resume=total(12, 7, 25, 42, A=4, B=2, C=2),
        talk=total(12, 13, 43, 48, A=3, B=4, C=4),
    ))
    yield Case("fork and swap", pin, c.dump(base), answer)
    yield Case("reordered keys", pin, c.dump(base, sort_keys=True), answer)
    singleton = fixture([{"1.group": (None, 0, {})}], ["a_b-3"], candidates=1, limit=0, cpu=0)
    pin = c._id(singleton["plan"])
    answer = dict(error=None, totals={"1.group": total(1, 0, 0, 0, **{"a_b-3": None})})
    line = c.dump(singleton)
    yield Case("single learner", pin, line, answer)
    yield Case("integer negative zero", pin, line.replace('"bytes":0', '"bytes":-0'), answer)

    links = dict(A=["B", "C"], B=["A", "C"], C=["A", "B"])
    wide = fixture([dict(g=(None, NS, {})), dict(g=("g", NS, links))],
                   ["A", "B", "C"], candidates=U32, limit=U32, cpu=NS)
    # Synthetic references only. No need to construct a multi-gigabyte payload.
    for row in wide["steps"]:
        for s in row["g"].values():
            s.update(bytes=U32, packet=c._id("large-packet"))
            for source in s["mail"].values():
                source["packet"] = s["packet"]
    totals = dict(g=total(6, 6, 6*U32, 6*NS, A=2, B=2, C=2))
    yield Case("wide sums", c._id(wide["plan"]), c.dump(wide), dict(error=None, totals=totals))


def cases():
    yield from accepted()
    base = exchange()
    pin = c._id(base["plan"])
    raw = c.dump(base)
    steps = base["steps"]
    old = steps[0]["talk"]
    shared = steps[1]["talk"]
    r = "plan.rounds."
    s = "steps.2.talk.A."
    invalid = "invalid_exchange"

    def bad(name, line, error=invalid):
        return Case(name, pin, line, dict(error=error, totals=None))

    def changed(name, edits, error=invalid):
        data = copy.deepcopy(base)
        c._patch(data, edits)
        return bad(name, c.dump(data), error)

    for name, line in [
        ("syntax", "{"), ("non-object", "[]"),
        ("duplicate plan", '{"plan":null,' + raw[1:]),
        ("duplicate cost", raw.replace('"cpu_ns":', '"cpu_ns":"6","cpu_ns":', 1)),
        ("duplicate entry", raw.replace('"mail":', '"mail":{},"mail":', 1)),
        ("exponent", raw.replace('"candidates":8', '"candidates":8e0', 1)),
    ]:
        yield bad(name, line)

    # Invalid plan structure must be rejected even with a now-stale pin.
    for path, value in [
        ("other", 0), ("plan", "$delete"), ("steps", None), ("plan.extra", None),
        ("plan.recipe", "A"*64), ("plan.rounds", []), (r+"1.extra", 0),
        (r+"0.inputs", {}), (r+"0.groups", {}), (r+"1.inputs.C", "$delete"),
        (r+"0.inputs.A.context", False), (r+"0.inputs.A.extra", 1),
        (r+"2.inputs.A.batch", "0"*63), (r+"0.groups.bad name", {}),
        (r+"0.groups.solo.from", "solo"), (r+"0.groups.talk.links.A", ["B"]),
        (r+"1.groups.solo.from", None), (r+"2.groups.talk.from", "pause"),
        (r+"3.groups.stop.from", "missing"), (r+"1.groups.talk.extra", True),
        (r+"1.groups.talk.links.C", "$delete"), (r+"1.groups.talk.links.D", []),
        (r+"1.groups.talk.links.A", ["C", "B"]), (r+"1.groups.talk.links.B", ["A", "A"]),
        (r+"2.groups.talk.links.C", ["C"]), (r+"2.groups.talk.links.A", ["D"]),
        (r+"2.groups.talk.links.B", "C"),
    ]:
        yield changed("invalid " + path, {path: value})

    for path, values in [
        ("plan.candidates", [0, -1, True, U32+1]), ("plan.bytes", [1.5, "7", U32+1]),
        ("plan.cpu_ns", [6, "06", None, str(NS+1)]),
        (s+"candidates", [-1, "8", 8.0, True, U32+1]), (s+"bytes", [-1, U32+1, False]),
        (s+"cpu_ns", [0, "-1", "01", "1.0", str(NS+1), "１２"]),
    ]:
        for v in values:
            yield changed(f"invalid {path} {v!r}", {path: v})
    for field in steps[2]["talk"]["A"]:
        yield changed("missing " + field, {s+field: "$delete"})
    for path, value in [
        ("extra", 0), ("on", "a"*63), ("run", "g"*64), ("state", "1"*65),
        ("packet", None), ("input.context", "A"*64), ("input.extra", 1),
        ("parent.state", "$delete"), ("parent.extra", 1),
        ("mail", []), ("mail.bad key", {}), ("mail.B.run", False),
        ("mail.C.packet", "$delete"), ("mail.C.extra", 2),
    ]:
        yield changed("invalid step " + path, {s+path: value})

    yield changed("changed limits", {"plan.bytes": 8}, "wrong_plan")
    yield changed("changed plan before coverage", {"plan.recipe": c._id("other"), "steps": []},
                  "wrong_plan")
    for path, value in [
        ("steps.3", "$delete"), ("steps", [*steps, steps[0]]),
        ("steps.0.solo", "$delete"), ("steps.1.more", steps[1]["solo"]),
        ("steps.2.pause.B", "$delete"), ("steps.3.talk.D", shared["A"]),
    ]:
        yield changed("coverage " + path, {path: value}, "wrong_coverage")

    for path, value in [
        ("on", shared["A"]["on"]), ("input.batch", shared["A"]["input"]["batch"]),
        ("input.context", shared["A"]["input"]["context"]),
    ]:
        yield changed("substituted " + path, {s+path: value}, "wrong_input")
    yield changed("run reused across rounds", {s+"run": old["A"]["run"]}, "reused_run")
    yield changed("run reused across groups", {s+"run": steps[2]["pause"]["A"]["run"]},
                  "reused_run")

    parent = steps[2]["talk"]["A"]["parent"]
    for name, path, value in [
        ("initial parent", "steps.0.solo.A.parent", parent),
        ("no parent", s+"parent", None),
        ("previous generation", s+"parent.run", old["A"]["run"]),
        ("wrong learner", s+"parent.run", shared["B"]["run"]),
        ("lost history", "steps.2.pause.A.parent.run", steps[1]["solo"]["A"]["run"]),
        ("other state", s+"parent.state", shared["C"]["state"]),
    ]:
        yield changed(name, {path: value}, "wrong_state")
    source = steps[2]["talk"]["A"]["mail"]["B"]
    for name, path, value in [
        ("initial message", "steps.0.solo.A.mail.B", source),
        ("missing sender", s+"mail.C", "$delete"),
        ("broken cutoff", "steps.2.pause.A.mail.B", source),
        ("extra sender", s+"mail.D", source),
        ("same bytes older run", s+"mail.B.run", old["B"]["run"]),
        ("same bytes other learner", s+"mail.B.run", shared["A"]["run"]),
        ("same bytes other group", s+"mail.B.run", steps[1]["solo"]["B"]["run"]),
        ("modified bytes", s+"mail.B.packet", shared["C"]["packet"]),
        ("stale after pause", "steps.3.resume.A.mail.C.run", shared["C"]["run"]),
    ]:
        yield changed(name, {path: value}, "wrong_mail")

    for field, value in [("candidates", 0), ("candidates", 7), ("candidates", 9),
                         ("bytes", 8), ("cpu_ns", "7")]:
        yield changed(f"budget {field} {value}", {s+field: value}, "wrong_budget")
    yield changed("unknown cost", {s+"cpu_ns": None}, "missing_cost")
    yield changed("unsent also bounded", {"steps.3.stop.C.bytes": 8}, "wrong_budget")

    # Error priorities are observable even if the JSON object order differs.
    for name, edits, code in [
        ("plan before steps", {"plan.bytes": 8, s+"cpu_ns": None}, "wrong_plan"),
        ("first round", {"steps.0.talk.C.cpu_ns": None, "steps.1.talk.A": "$delete"},
         "missing_cost"),
        ("coverage before slots", {"steps.2.pause.A.cpu_ns": None, "steps.2.talk.C": "$delete"},
         "wrong_coverage"),
        ("sorted group", {"steps.2.pause.C.cpu_ns": None, s+"bytes": 8}, "missing_cost"),
        ("sorted subject", {s+"cpu_ns": None, "steps.2.talk.C.bytes": 8}, "missing_cost"),
        ("input before reuse", {s+"on": shared["A"]["on"], s+"run": shared["A"]["run"]},
         "wrong_input"),
        ("reuse before state", {s+"run": shared["A"]["run"], s+"parent": None}, "reused_run"),
        ("state before mail", {s+"parent": None, s+"mail": {}}, "wrong_state"),
        ("mail before budget", {s+"mail": {}, s+"bytes": 8}, "wrong_mail"),
        ("known excess", {s+"bytes": 8, s+"cpu_ns": None}, "wrong_budget"),
    ]:
        yield changed(name, edits, code)


class TestExchange(unittest.TestCase):
    def test_vectors(self):
        vectors = list(cases())
        self.assertEqual(len(vectors), len({v.name for v in vectors}))
        self.assertEqual(len(vectors), len({(v.pin, v.line) for v in vectors}))
        for case in vectors:
            self.assertEqual(case.expected["error"] is None, case.expected["totals"] is not None)

    def test_ledger(self):
        # Check the manually fixed totals by following each final path backwards.
        for case in accepted():
            data = c.load(case.line)
            plan, rows = data["plan"], data["steps"]
            self.assertEqual(c._id(plan), case.pin)
            self.assertEqual(set(rows[-1]), set(case.expected["totals"]))
            for group, want in case.expected["totals"].items():
                last = dict.fromkeys(rows[-1][group])
                steps = messages = size = cpu = 0
                for i in range(len(rows), 0, -1):
                    spec = plan["rounds"][i-1]
                    links = spec["groups"][group]
                    prev = rows[i-2][links["from"]] if i > 1 else {}
                    for subject, step in rows[i-1][group].items():
                        on = c._id(dict(plan=case.pin, round=i, group=group, subject=subject))
                        self.assertEqual(on, step["on"])
                        self.assertEqual(spec["inputs"][subject], step["input"])
                        self.assertEqual(links["links"][subject], sorted(step["mail"]))
                        if prev:
                            self.assertEqual(step["parent"], {k: prev[subject][k] for k in ("run", "state")})
                        else:
                            self.assertIsNone(step["parent"])
                        steps += 1
                        cpu += int(step["cpu_ns"])
                        for sender, info in step["mail"].items():
                            self.assertEqual(info, {k: prev[sender][k] for k in ("run", "packet")})
                            last[subject] = last[subject] or i
                            messages += 1
                            size += prev[sender]["bytes"]
                    group = links["from"]
                self.assertEqual(want, total(steps, messages, size, cpu, **last))


def run(command):
    batches = {}
    for case in cases():
        batches.setdefault(case.pin, []).append(case)
    for pin, batch in batches.items():
        c.check(command + ["--exchange", pin], [v.line for v in batch],
                [v.expected for v in batch], timeout=30, offline=True)
    print(f"Exchange agrees on {sum(map(len, batches.values()))} cases across {len(batches)} plan pins")


if __name__ == "__main__":
    if sys.argv[1:] == ["--emit"]:
        case = next(accepted())
        print(case.pin, file=sys.stderr)
        print(case.line)
    elif len(sys.argv) > 2 and sys.argv[1] == "--":
        run(sys.argv[2:])
    else:
        unittest.main()
