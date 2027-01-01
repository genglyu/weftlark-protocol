"""Portable capability revisions and matches against existing Capability 1 answers."""

import copy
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
    args: tuple
    line: str
    expected: dict


SEED, PROMOTE, ROLLBACK = [
    c.load(lines[0])["selection"]
    for name, _, lines, _ in c.learning_traces()
    if name in ("M-01", "M-02", "M-03")
]
CAP = {name: (lines[0], out[0]) for name, _, lines, out in c.capability_traces()}


def policy(revision):
    projected = {
        name: dict(need=e["need"], criterion=e["criterion"])
        for name, e in revision["entries"].items()
    }
    return c._id(dict(revision, entries=projected))


def version(scope, entries, previous=None, source=None, withdrawn=None):
    return dict(
        capability_set="1",
        scope=scope,
        entries=entries,
        withdrawn=withdrawn or {},
        previous=None if previous is None else c._id(previous),
        source=None if source is None else c._id(source),
    )


def example():
    local = c.load(CAP["CAP-01"][0])
    remote = c.load(CAP["CAP-05"][0])
    needs = local["offers"]["catch"]["requires"]
    scope = {k: PROMOTE[k] for k in ("subject", "world", "domain")}

    def entry(need, offer, code=None, selection=None):
        return dict(
            need=need,
            criterion=c._id(["assess", need["port"]["schema"]]),
            kind=offer["kind"],
            implementation=offer["implementation"],
            code=code,
            selection=selection,
        )

    # The remote bench has a native edge detector. Locally a converter remains in use.
    edge = entry(needs["eyes"], local["offers"]["bridge"], c._id("edge.program"))
    distance = entry(local["offers"]["bridge"]["requires"]["ray"], local["offers"]["beam"])
    memory = entry(needs["learned"], local["offers"]["memory"], selection=PROMOTE)
    catch = entry(local["goal"], local["offers"]["catch"])
    source = version(
        dict(scope, subject="remote"),
        {
            "range": distance,
            "edge": entry(needs["eyes"], remote["offers"]["direct"]),
            "Export": entry(
                dict(needs["learned"], kinds=["service"]),
                dict(kind="service", implementation=c._id("archive.service")),
            ),
        },
    )
    previous = version(
        scope,
        {
            "range": distance,
            "edge": edge,
            "history": dict(memory, selection=SEED),
            "catch": dict(catch, need=dict(local["goal"], within_ns="14")),
        },
    )
    revision = version(
        scope,
        {
            "edge": edge,
            "history": memory,
            "catch": catch,
            "jaw": entry(needs["hands"], local["offers"]["jaw"]),
        },
        previous,
        source,
        {"range": c._id("raw.range.withdrawal")},
    )
    # No shared references across the records under test.
    return c.load(c.dump(dict(previous=previous, source=source, revision=revision)))


def revision_cases():
    p = example()
    rev = p["revision"]
    pin = policy(rev)
    changes = dict(
        catch="redefined", history="updated", jaw="added", range="retired", edge="unchanged"
    )

    def success(name, data, delta, only=None):
        current = data["revision"]
        return Case(
            name,
            ("--revision", policy(current)),
            c.dump(data),
            dict(error=None, revision_id=c._id(current), changes=delta, source_only=only or []),
        )

    def reject(name, raw, code="invalid_revision"):
        return Case(
            name,
            ("--revision", pin),
            raw,
            dict(error=code, revision_id=None, changes=None, source_only=None),
        )

    only = ["Export", "range"]
    yield success("mixed", p, changes, only)
    for field, value in (
        ("code", None),
        ("kind", "sensor"),
        ("implementation", c._id("new")),
        ("criterion", c._id("new")),
    ):
        q = copy.deepcopy(p)
        q["revision"]["entries"]["edge"][field] = value
        status = "redefined" if field == "criterion" else "updated"
        yield success(field, q, dict(changes, edge=status), only)
    q = copy.deepcopy(p)
    q["revision"]["entries"]["history"]["selection"] = ROLLBACK
    yield success("same release new selection", q, changes, only)

    empty = version(rev["scope"], {})
    yield success("empty", dict(previous=None, source=None, revision=empty), {})
    entries = {f"channel.{i}": rev["entries"]["jaw"] for i in range(513)}
    wide = version(rev["scope"], entries)
    yield success(
        "wide", dict(previous=None, source=None, revision=wide), dict.fromkeys(entries, "added")
    )
    reasons = dict.fromkeys(rev["entries"], c._id("withdraw"))
    retired = version(rev["scope"], {}, rev, withdrawn=reasons)
    yield success(
        "retire all",
        dict(previous=rev, source=None, revision=retired),
        dict.fromkeys(reasons, "retired"),
    )

    hist = "revision.entries.history.selection"
    edge = "revision.entries.edge"
    for path, value in (
        ("extra", True),
        ("revision", None),
        ("revision.capability_set", 1),
        ("previous.scope.subject", "bad name"),
        ("source.scope.domain", "A" * 64),
        ("source.entries.bad name", rev["entries"]["edge"]),
        ("source.withdrawn.other", c._id("reason")),
        ("revision.withdrawn.edge", c._id("reason")),
        ("revision.withdrawn.range", "reason"),
        (edge + ".code", "$delete"),
        (edge + ".criterion", None),
        (edge + ".implementation", "latest"),
        (edge + ".kind", "service"),
        (edge + ".selection", SEED),
        (hist, None),
        (hist + ".review", None),
        (hist + ".action", "seed"),
        (hist + ".extra", 1),
        (edge + ".need.kinds", ["sensor", "adapter"]),
        (edge + ".need.period_ns", "0"),
        (edge + ".need.within_ns", str(2**63)),
        (edge + ".need.port.schema", "$delete"),
        ("revision.entries.jaw.need.limits.x.1", False),
        ("revision.entries.jaw.need.limits.x.2", -7),
    ):
        q = copy.deepcopy(p)
        c._patch(q, {path: value})
        yield reject(path, c.dump(q))

    for path, value, error in (
        (hist + ".subject", "other", "wrong_selection"),
        (hist + ".domain", c._id("elsewhere"), "wrong_selection"),
        ("previous.entries.history.selection.world", "physical", "wrong_selection"),
        ("source.entries.history", rev["entries"]["history"], "wrong_selection"),
        ("revision.previous", None, "invalid_revision"),
        ("previous", None, "stale_revision"),
        ("revision.previous", c._id("old"), "stale_revision"),
        ("source", None, "wrong_source"),
        ("revision.source", None, "wrong_source"),
        ("revision.withdrawn", {}, "wrong_withdrawal"),
        ("revision.withdrawn.unknown", c._id("reason"), "wrong_withdrawal"),
        ("revision.withdrawn.range", c._id("other"), "wrong_policy"),
        (edge + ".need.within_ns", "7", "wrong_policy"),
        (edge + ".criterion", c._id("new"), "wrong_policy"),
    ):
        q = copy.deepcopy(p)
        c._patch(q, {path: value})
        yield reject(f"{error} {path}", c.dump(q), error)
    for side, subject, error in (
        ("previous", "other", "stale_revision"),
        ("source", rev["scope"]["subject"], "wrong_source"),
    ):
        q = copy.deepcopy(p)
        q[side]["scope"]["subject"] = subject
        if side == "previous":
            q[side]["entries"]["history"]["selection"]["subject"] = subject
        q["revision"][side] = c._id(q[side])
        yield reject(f"{side} scope", c.dump(q), error)
    yield reject("duplicate", c.dump(p).replace('"code":', '"code":null,"code":', 1))
    yield reject("syntax", "{")


def match_cases():
    rev = example()["revision"]
    base = c.load(CAP["CAP-01"][0])
    scope = c._id(base["scope"])
    root = c._id(rev)

    def match(name, expected, snapshot=base, key="catch", current=rev, pin=None, host=scope):
        if isinstance(expected, str):
            expected = dict(error=expected, reasons=[], plan=None, plan_id=None)
        raw = snapshot if isinstance(snapshot, str) else c.dump(snapshot)
        line = c.dump(dict(revision=current, name=key))[:-1] + ',"snapshot":' + raw + "}"
        return Case(name, ("--match", pin or c._id(current), host), line, expected)

    # Preserve the original bytes, including nested duplicate keys and float syntax.
    for name, (raw, answer) in CAP.items():
        if name == "CAP-84":
            answer = "invalid_revision"
        elif answer["plan"] and c.load(raw)["goal"] != base["goal"]:
            answer = "wrong_goal"
        yield match(name, answer, raw)

    yield match("retired", "unlisted", key="range")
    yield match("source only", "unlisted", key="Export")
    yield match("invalid name", "invalid_revision", key="bad name")
    yield match("stale before lookup", "stale_revision", key="missing", pin=c._id("old"))
    yield match("stale host", "wrong_scope", host=c._id("other"))
    yield match("resolve before scope", CAP["CAP-44"][1], CAP["CAP-44"][0], host=c._id("old"))
    physical = copy.deepcopy(base)
    physical["scope"]["world"] = "physical"
    for check in physical["checks"].values():
        check["scope"] = c._id(physical["scope"])
    yield match("different world", "wrong_scope", physical, host=c._id(physical["scope"]))
    for path, value, error in (
        ("extra", True, "invalid_revision"),
        ("entries.history.selection.domain", c._id("foreign"), "wrong_selection"),
        ("entries.catch.code", c._id("new"), "stale_revision"),
        ("entries.catch.implementation", c._id("new"), "wrong_implementation"),
    ):
        changed = copy.deepcopy(rev)
        c._patch(changed, {path: value})
        yield match(
            path, error, current=changed, pin=None if error == "wrong_implementation" else root
        )

    # Both edge providers have the same implementation digest. The faster native sensor
    # wins the search, while the revision names the adapter.
    edge = c.load(CAP["CAP-05"][0])
    edge["goal"] = rev["entries"]["edge"]["need"]
    yield match("winning kind", "wrong_implementation", edge, "edge")

    # A memory as the root must bind the exact selection even across A -> B -> A.
    memory = copy.deepcopy(base)
    memory["goal"] = rev["entries"]["history"]["need"]
    offer, check = memory["offers"]["memory"], memory["checks"]["memory"]
    for choice in (PROMOTE, SEED):
        offer["selection"] = check["selection"] = c._id(choice)
        check["offer"] = c._id(dict(id="memory", offer=offer))
        if choice == SEED:
            rollback = copy.deepcopy(rev)
            rollback["entries"]["history"]["selection"] = ROLLBACK
            yield match("old seed", "wrong_implementation", memory, "history", rollback)
        else:
            step = dict(provider="memory", offer=check["offer"], proof=c._id(check))
            plan = dict(
                capability="1",
                scope=scope,
                goal=c._id(memory["goal"]),
                steps=[step],
                delay_ns="1",
                until_ns="140",
            )
            reply = dict(error=None, reasons=[], plan=plan, plan_id=c._id(plan))
            yield match("selected memory", reply, memory, "history")


class CapabilitySetTests(unittest.TestCase):
    def test_policy_and_content(self):
        cases = {v.name: v for v in revision_cases()}
        mixed = cases["mixed"]
        self.assertEqual(mixed.line, c.dump(example()))
        self.assertEqual(
            mixed.args[1], "2bd1124417975e9c880d73e0824460704cecca86bc7ac5c77113d2d959f73997"
        )
        self.assertEqual(
            mixed.expected["revision_id"],
            "ec77b2c84993e42cbf24219eb60ffc0f0fa563a81c3b93b867a3cc9056cc353f",
        )
        for name in ("kind", "code", "implementation", "same release new selection"):
            self.assertEqual(cases[name].args, mixed.args)
            self.assertNotEqual(
                cases[name].expected["revision_id"], mixed.expected["revision_id"]
            )
        self.assertNotEqual(cases["criterion"].args, mixed.args)
        self.assertEqual(SEED["release_id"], ROLLBACK["release_id"])
        self.assertNotEqual(c._id(SEED), c._id(ROLLBACK))

    def test_local_changes(self):
        for case in revision_cases():
            out = case.expected
            if out["error"]:
                self.assertTrue(
                    all(out[k] is None for k in ("revision_id", "changes", "source_only"))
                )
                continue
            p = c.load(case.line)
            r = p["revision"]
            before, source = (p[k]["entries"] if p[k] else {} for k in ("previous", "source"))
            after = r["entries"]
            self.assertEqual(c._id(r), out["revision_id"])
            self.assertEqual(r["withdrawn"].keys(), before.keys() - after.keys())
            self.assertEqual(out["source_only"], sorted(source.keys() - after.keys()))
            self.assertEqual(out["changes"].keys(), before.keys() | after.keys())
            for key, status in out["changes"].items():
                if key not in after or key not in before:
                    self.assertEqual(status, "retired" if key in before else "added")
                elif any(before[key][k] != after[key][k] for k in ("need", "criterion")):
                    self.assertEqual(status, "redefined")
                else:
                    self.assertEqual(
                        status, "updated" if before[key] != after[key] else "unchanged"
                    )

    def test_original_replies(self):
        cases = {v.name: v.expected for v in match_cases()}
        changed = {k: cases[k]["error"] for k, (_, out) in CAP.items() if cases[k] != out}
        self.assertEqual(
            changed,
            {"CAP-14": "wrong_goal", "CAP-18": "wrong_goal", "CAP-84": "invalid_revision"},
        )
        selected = cases["selected memory"]
        self.assertEqual(selected["plan_id"], c._id(selected["plan"]))
        for case in ("old seed", "winning kind", "entries.catch.implementation"):
            self.assertEqual(
                cases[case],
                dict(error="wrong_implementation", reasons=[], plan=None, plan_id=None),
            )

    def test_distinct_inputs(self):
        cases = [*revision_cases(), *match_cases()]
        self.assertEqual(len(cases), len({(v.args, v.line) for v in cases}))


def run(command):
    for label, suite in (("revision", revision_cases), ("match", match_cases)):
        batches = {}
        for case in suite():
            batches.setdefault(case.args, []).append(case)
        for args, batch in batches.items():
            c.check(
                [*command, *args],
                [v.line for v in batch],
                [v.expected for v in batch],
                timeout=30,
                offline=True,
            )
        print(f"Capability set {label} agrees on {sum(map(len, batches.values()))} cases")


if __name__ == "__main__":
    if sys.argv[1:] == ["--emit"]:
        packet = example()
        print(policy(packet["revision"]), file=sys.stderr)
        print(c.dump(packet))
    elif len(sys.argv) > 2 and sys.argv[1] == "--":
        run(sys.argv[2:])
    else:
        unittest.main()
