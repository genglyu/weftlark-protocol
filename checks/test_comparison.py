"""Independent Comparison 1 scores, linked examples and JSON Lines checks."""

import copy
import itertools
import sys
import unittest
from pathlib import Path
from typing import NamedTuple

if __package__:
    from . import conformance as c
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import conformance as c


def learning(case):
    return next(c.load(lines[0]) for name, _, lines, _ in c.learning_traces() if name == case)


def fact(grade="pass", **times):
    if grade in (None, "skipped"):
        return grade
    return dict(grade=grade, start="9", sample="10", ready="18", end="20") | times


def relink(packet):
    """Refresh all dependent references after editing the plan, report or claims."""
    decision = packet["learning"]
    change, review = decision["change"], decision["review"]
    change["plan"] = c._id(packet["plan"])
    review["change"] = packet["report"]["change"] = c._id(change)
    review["report"] = c._id(packet["report"])
    decision["selection"]["review"] = c._id(review)


def service_profile(d):
    """Use a synthetic archive service with its own interface, artifacts and scope."""
    base = d["base"]
    base["contract"].update(
        skill="archive",
        profile="archive.1",
        mode="quota",
        frame="store",
        criterion="readback",
        axes=[dict(name="batch", unit="pages", min=1, max=100, max_step=10)],
        inputs=[dict(name="pending", unit="pages")],
    )
    for key in ("skill", "monitor", "verifier"):
        base["artifacts"][key] = c._id(["archive", key])
    d["candidate"] = dict(copy.deepcopy(base), parent=c._id(base))
    d["candidate"]["artifacts"]["memory"] = c._id("archive.memory")
    seed, selection = d["history"][0], d["selection"]
    for choice in (seed, selection):
        choice.update(subject="archive", domain=c._id("archive.domain"))
    seed["release_id"] = c._id(base)
    selection.update(previous=c._id(seed), release_id=c._id(d["candidate"]))
    change = d["change"]
    change.update(
        parent=c._id(seed), candidate=c._id(d["candidate"]), method=c._id("archive.fit")
    )
    change["practice"] = [dict(group=c._id("train"), run="train", evidence=c._id("train.log"))]
    change["holdout"] = [c._id("burst"), c._id("steady")]
    for trial, group, run in zip(
        d["review"]["trials"], change["holdout"], ("burst", "steady"), strict=True
    ):
        trial["group"] = group
        for side in ("before", "after"):
            trial[side] = dict(run=run + "." + side, evidence=c._id([run, side]))


def example(scene="control"):
    d = learning("M-02")
    if scene == "service":
        service_profile(d)
        rules = [
            (dict(readback="gain", integrity="must"), dict(bytes="4096")),
            (dict(seek="must", compatible="keep"), {}),
        ]
    elif scene == "control":
        rules = [
            (dict(target="gain", exit="must", steady="keep"), dict(reads="3")),
            (dict(clear="must"), {}),
        ]
    else:
        raise ValueError(scene)
    plan = dict(comparison="1", criteria=c._id([scene, "criteria"]), groups={})
    report = dict(comparison="1", groups={})
    for trial, (checks, limits) in zip(d["review"]["trials"], rules, strict=True):
        group = trial["group"]
        plan["groups"][group] = dict(kind="holdout", checks=checks, limits=limits)
        pair = report["groups"][group] = {}
        for side in ("before", "after"):
            pair[side] = dict(
                trial[side],
                checks={
                    k: fact("fail" if side == "before" and rule == "gain" else "pass")
                    for k, rule in checks.items()
                },
                costs={
                    k: str(int(v) + 1) if side == "before" else v for k, v in limits.items()
                },
            )
    if scene == "control":
        # Revisit a practiced condition with two fresh runs outside the holdout set.
        old = d["change"]["practice"][0]["group"]
        plan["groups"][old] = dict(kind="regression", checks=dict(stop="must"), limits={})
        report["groups"][old] = {
            side: dict(
                run="old." + side,
                evidence=c._id(["old", side]),
                checks=dict(stop=fact()),
                costs={},
            )
            for side in ("before", "after")
        }
    packet = dict(learning=d, plan=plan, report=report)
    relink(packet)
    return packet


def observed(x):
    if x in (None, "skipped"):
        return "unknown"
    if int(x["start"]) <= int(x["sample"]) <= int(x["ready"]) <= int(x["end"]):
        return x["grade"]
    return "unknown"


def finding(mode, a, b):
    before, after = observed(a), observed(b)
    if mode == "must":
        return after
    if "unknown" in (before, after):
        return "unknown"
    if mode == "keep":
        return "fail" if (before, after) == ("pass", "fail") else "pass"
    if mode == "gain":
        return "pass" if (before, after) == ("fail", "pass") else "fail"
    raise ValueError(mode)


def budget(limit, before, after):
    if after is not None and int(after) > int(limit):
        return "fail"
    return "unknown" if None in (before, after) else "pass"


def combine(grades):
    return min(grades, key=("fail", "unknown", "pass").index)


def scores(packet):
    """Only score structurally valid pairs. Invalid cases have fixed replies below."""
    groups = {}
    for group, rule in packet["plan"]["groups"].items():
        pair = packet["report"]["groups"][group]
        a, b = pair["before"], pair["after"]
        checks = {
            k: finding(mode, a["checks"][k], b["checks"][k])
            for k, mode in rule["checks"].items()
        }
        limits = {
            k: budget(limit, a["costs"][k], b["costs"][k])
            for k, limit in rule["limits"].items()
        }
        groups[group] = dict(
            finding=combine(itertools.chain(checks.values(), limits.values())),
            checks=checks,
            limits=limits,
        )
    return groups


class Case(NamedTuple):
    name: str
    pin: str
    line: str
    expected: dict


def graded(name, packet, claim=None):
    groups = scores(packet)
    grade = combine(g["finding"] for g in groups.values())
    error = {"pass": None, "fail": "regression", "unknown": "insufficient_evidence"}[grade]
    d = packet["learning"]
    for trial in d["review"]["trials"]:
        trial["finding"] = groups[trial["group"]]["finding"]
    if claim is not None:
        trial = d["review"]["trials"][0]
        if claim == trial["finding"]:
            raise ValueError("expected a contradictory claim")
        trial["finding"] = claim
        error = "wrong_finding"
    relink(packet)
    accepted = c._id(d["selection"]) if error is None else None
    return Case(
        name,
        c._id(packet["plan"]),
        c.dump(packet),
        dict(error=error, accepted=accepted, groups=groups),
    )


def rejected(name, pin, raw, error):
    return Case(name, pin, raw, dict(error=error, accepted=None, groups=None))


def cases():
    control = example()
    first, second = control["learning"]["change"]["holdout"]
    old = control["learning"]["change"]["practice"][0]["group"]
    pin = c._id(control["plan"])
    plan = f"plan.groups.{first}"
    pair = f"report.groups.{first}"
    past = f"report.groups.{old}"
    target = pair + ".after.checks.target"
    reads = pair + ".after.costs.reads"

    def edited(changes):
        packet = copy.deepcopy(control)
        c._patch(packet, changes)
        return packet

    yield graded("control", control)
    yield graded("service", example("service"))
    archive = example("service")
    steady = archive["learning"]["change"]["holdout"][1]
    archive["report"]["groups"][steady]["after"]["checks"]["compatible"] = fact("fail")
    yield graded("service incompatible", archive)
    swapped = copy.deepcopy(control)
    swapped["learning"]["review"]["trials"].reverse()
    yield graded("reordered trials", swapped)

    # Use opposite inclusive endpoints for the two runs in the truth tables.
    for key in ("target", "steady", "exit"):
        for a, b in itertools.product(("pass", "fail", None, "skipped"), repeat=2):
            yield graded(
                f"{key} {a} to {b}",
                edited(
                    {
                        pair + ".before.checks." + key: fact(a, sample="9"),
                        pair + ".after.checks." + key: fact(b, ready="20"),
                    }
                ),
            )
    for a, b in itertools.product((None, "0", "10"), (None, "0", "3", "4", "10")):
        yield graded(f"reads {a} to {b}", edited({pair + ".before.costs.reads": a, reads: b}))

    maximum = str(2**63 - 1)
    for name, changes in (
        ("both endpoints", {target: fact(sample="9", ready="20")}),
        ("single instant", {target: fact(start="0", sample="0", ready="0", end="0")}),
        ("largest timestamp", {target: fact(sample=maximum, ready=maximum, end=maximum)}),
        ("largest cost", {plan + ".limits.reads": maximum, reads: maximum}),
        ("early sample", {target: fact(sample="8")}),
        ("late failure", {target: fact("fail", ready="21")}),
        ("late baseline", {pair + ".before.checks.target": fact("fail", ready="21")}),
        ("skipped and cheap", {target: "skipped", reads: "0"}),
        ("failed and cheap", {target: fact("fail"), reads: "0"}),
        ("old skill lost", {past + ".after.checks.stop": fact("fail")}),
        ("missing old skill", {past + ".after.checks.stop": None}),
        ("failure over missing", {target: None, past + ".after.checks.stop": fact("fail")}),
        ("missing over gain", {f"report.groups.{second}.after.checks.clear": None}),
        ("cost over missing", {target: "skipped", reads: "4"}),
    ):
        yield graded(name, edited(changes))
    for name, value, claim in (
        ("failure rewritten", fact("fail"), "pass"),
        ("skip rewritten", "skipped", "pass"),
        ("unknown rewritten", None, "pass"),
        ("invented failure", fact(), "fail"),
        ("invented uncertainty", fact(), "unknown"),
    ):
        yield graded(name, edited({target: value}), claim)
    yield graded(
        "false claim before regression",
        edited({target: None, past + ".after.checks.stop": fact("fail")}),
        "pass",
    )

    # Cover the tail of both independent maps, beyond a fixed 512-entry buffer.
    wide = copy.deepcopy(control)
    group = wide["plan"]["groups"][first]
    for i in range(513):
        check, limit = f"z_check_{i:03}", f"z_limit_{i:03}"
        group["checks"][check] = "must"
        group["limits"][limit] = "1"
        for side in ("before", "after"):
            record = wide["report"]["groups"][first][side]
            record["checks"][check] = fact()
            record["costs"][limit] = "1"
    yield graded("wide", wide)
    tail = wide["report"]["groups"][first]["after"]
    tail["checks"]["z_check_512"] = fact("fail")
    tail["costs"]["z_limit_512"] = "2"
    yield graded("wide tail", wide)

    # Recompute links up to the selection even when the underlying assertion is false.
    for name, changes in (
        ("unknown version", {"plan.comparison": "2"}),
        ("report version", {"report.comparison": 1}),
        ("invalid criteria", {"plan.criteria": "A" * 64}),
        ("invalid group", {"plan.groups.bad": control["plan"]["groups"][first]}),
        ("empty plan", {"plan.groups": {}}),
        ("no requirements", {plan + ".checks": {}}),
        ("keep alone", {plan + ".checks": {"steady": "keep"}}),
        ("unknown mode", {plan + ".checks.exit": "may"}),
        ("unknown kind", {plan + ".kind": "practice"}),
        ("invalid key", {plan + ".checks.bad key": "must"}),
        ("extra field", {pair + ".before.extra": True}),
        ("missing costs", {pair + ".before.costs": "$delete"}),
        ("missing side", {pair + ".before": "$delete"}),
        ("invalid run", {pair + ".before.run": ""}),
        ("invalid evidence", {past + ".after.evidence": "missing"}),
        ("invalid check", {target: "pass"}),
        ("unknown as grade", {target + ".grade": "unknown"}),
        ("missing ready", {target + ".ready": "$delete"}),
        ("time reversal", {target + ".ready": "9"}),
        ("empty window", {target + ".end": "8"}),
        ("extra in fact", {target + ".source": "prediction"}),
        ("null limit", {plan + ".limits.reads": None}),
    ):
        p = edited(changes)
        relink(p)
        yield rejected(name, c._id(p["plan"]), c.dump(p), "invalid_comparison")
    for k, v in itertools.product(
        (reads, target + ".sample", plan + ".limits.reads"),
        (True, 1, 0.0, "00", "+1", "-1", "1e2", "１", "", str(2**63)),
    ):
        p = edited({k: v})
        relink(p)
        yield rejected(
            f"bad decimal {k} {v!r}", c._id(p["plan"]), c.dump(p), "invalid_comparison"
        )

    # Test the external pin separately from all internal references.
    modified = edited({plan + ".limits.reads": "100", reads: "90"})
    relink(modified)
    yield rejected("relaxed plan", pin, c.dump(modified), "wrong_plan")
    stale = edited({plan + ".limits.reads": "4"})
    yield rejected("old change plan", c._id(stale["plan"]), c.dump(stale), "wrong_plan")
    yield rejected("unlinked report", pin, c.dump(edited({reads: "2"})), "wrong_report")
    other = edited({"report.change": c._id("other")})
    d = other["learning"]
    d["review"]["report"] = c._id(other["report"])
    d["selection"]["review"] = c._id(d["review"])
    yield rejected("wrong report change", pin, c.dump(other), "wrong_report")
    changed = edited({"learning.candidate.contract.criterion": "different"})
    d = changed["learning"]
    d["selection"]["release_id"] = d["change"]["candidate"] = c._id(d["candidate"])
    relink(changed)
    yield rejected("changed criterion", pin, c.dump(changed), "wrong_lineage")
    for name, code, changes in (
        ("lost holdout", "wrong_plan", {plan + ".kind": "regression"}),
        ("extra holdout", "wrong_plan", {f"plan.groups.{old}.kind": "holdout"}),
        ("empty report", "wrong_report", {"report.groups": {}}),
        ("missing regression", "wrong_report", {past: "$delete"}),
        (
            "extra group",
            "wrong_report",
            {"report.groups." + c._id("extra"): control["report"]["groups"][old]},
        ),
        ("missing check", "wrong_report", {target: "$delete"}),
        ("extra check", "wrong_report", {pair + ".before.checks.extra": None}),
        ("missing cost", "wrong_report", {reads: "$delete"}),
        ("extra cost", "wrong_report", {past + ".before.costs.extra": "1"}),
        ("wrong original", "wrong_report", {pair + ".before.evidence": c._id("other")}),
        ("wrong run", "wrong_report", {pair + ".after.run": "other"}),
        ("wrong run before split", "wrong_report", {pair + ".after.run": "learn"}),
        ("practice run reused", "invalid_split", {past + ".after.run": "learn"}),
        ("regression run reused", "invalid_split", {past + ".after.run": "old.before"}),
        (
            "practice proof reused",
            "invalid_split",
            {
                past + ".before.evidence": control["learning"]["change"]["practice"][0][
                    "evidence"
                ]
            },
        ),
        (
            "holdout proof reused",
            "invalid_split",
            {past + ".after.evidence": control["report"]["groups"][first]["after"]["evidence"]},
        ),
        ("stale selection", "stale_selection", {"learning.selection.previous": c._id("old")}),
        ("learning version", "invalid_learning", {"learning.change.learning": "2"}),
        ("changed scope", "wrong_domain", {"learning.selection.world": "physical"}),
        ("self review", "wrong_review", {"learning.review.reviewer": "provider"}),
        (
            "review before shape",
            "wrong_review",
            {"learning.review.reviewer": "provider", target: "invalid"},
        ),
        (
            "shape before plan",
            "invalid_comparison",
            {plan + ".kind": "regression", target: "bad"},
        ),
        ("practice leak", "invalid_split", {"learning.change.practice.0.group": first}),
    ):
        p = edited(changes)
        relink(p)
        yield rejected(name, c._id(p["plan"]), c.dump(p), code)

    raw = c.dump(control)
    for name, line in (
        ("syntax", "{"),
        ("non-object", "[]"),
        ("extra outer field", '{"pin":"' + pin + '",' + raw[1:]),
        ("duplicate outer", '{"report":null,' + raw[1:]),
        ("duplicate nested", raw.replace('"grade":', '"grade":"pass","grade":', 1)),
        ("seed", c.dump(dict(control, learning=learning("M-01")))),
        ("rollback", c.dump(dict(control, learning=learning("M-03")))),
    ):
        yield rejected(name, pin, line, "invalid_comparison")


class TestComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        vectors = list(cases())
        cls.by_name = {v.name: v for v in vectors}
        if len(vectors) != len(cls.by_name):
            raise ValueError("duplicate case name")
        if len(vectors) != len({(v.pin, v.line) for v in vectors}):
            raise ValueError("repeated input with the same plan pin")

    def test_examples(self):
        spec = c.read("profiles/learning/comparison-v1.json")
        for scene, pin, selection in (
            (
                "control",
                "3b4a8a4191f966f3afffb238071fcfaad2d530d3bbd774feff94a978e679e192",
                "6762a781a260a77f7d7a5e8e12ec7831af36ab00f6f7ae4709cc41e22bee2a2a",
            ),
            (
                "service",
                "14cd6d0d16d6b93b0a421b7cd79d1798c2cfef1d81e1731b2f9f19694bc69d7b",
                "c5d4fe4080e7f4c124d8c860ace1844c25ea61566619fd7c83a85418d0fe4a2d",
            ),
        ):
            case = self.by_name[scene]
            self.assertEqual(case.pin, pin)
            self.assertEqual(case.line, c.dump(example(scene)))
            self.assertEqual(case.expected["accepted"], selection)
            self.assertIsNone(case.expected["error"])
            p = c.load(case.line)
            self.assertEqual(p.keys(), set(spec["input"]))
            self.assertEqual(case.expected.keys(), set(spec["output"]))
            for name in ("plan", "report"):
                self.assertEqual(p[name].keys(), set(spec[name]))
                self.assertEqual(p[name]["comparison"], spec["comparison"])
            for key, rule in p["plan"]["groups"].items():
                self.assertEqual(rule.keys(), set(spec["group"]))
                pair = p["report"]["groups"][key]
                self.assertEqual(pair.keys(), set(spec["pair"]))
                for side in pair.values():
                    self.assertEqual(side.keys(), set(spec["side"]))
                    for reading in side["checks"].values():
                        self.assertEqual(reading.keys(), set(spec["measurement"]))
                self.assertEqual(case.expected["groups"][key].keys(), set(spec["result"]))

    def test_truth_tables(self):
        # Rows and columns both use pass, fail, absent, skipped in that order.
        values = ("pass", "fail", None, "skipped")
        for mode, rows in {
            "must": ["PF??", "PF??", "PF??", "PF??"],
            "keep": ["PF??", "PP??", "????", "????"],
            "gain": ["FF??", "PF??", "????", "????"],
        }.items():
            for a, row in zip(values, rows, strict=True):
                for b, verdict in zip(values, row, strict=True):
                    self.assertEqual(
                        finding(mode, fact(a), fact(b)),
                        {"P": "pass", "F": "fail", "?": "unknown"}[verdict],
                    )

    def test_priority_and_boundaries(self):
        for error, names in {
            None: [
                "both endpoints",
                "single instant",
                "largest timestamp",
                "largest cost",
                "reads 0 to 3",
                "wide",
                "reordered trials",
            ],
            "insufficient_evidence": [
                "early sample",
                "late failure",
                "late baseline",
                "skipped and cheap",
                "missing old skill",
                "reads None to 3",
            ],
            "regression": [
                "old skill lost",
                "failed and cheap",
                "failure over missing",
                "cost over missing",
                "reads None to 4",
                "wide tail",
                "service incompatible",
            ],
            "wrong_finding": [
                "failure rewritten",
                "skip rewritten",
                "unknown rewritten",
                "false claim before regression",
            ],
        }.items():
            for name in names:
                self.assertEqual(self.by_name[name].expected["error"], error, name)

    def test_scored_links(self):
        for case in self.by_name.values():
            groups = case.expected["groups"]
            if groups is None:
                self.assertIsNone(case.expected["accepted"])
                continue
            with self.subTest(case=case.name):
                p = c.load(case.line)
                d = p["learning"]
                seed, selection = d["history"][0], d["selection"]
                change, review = d["change"], d["review"]
                self.assertEqual(c._id(d["base"]), seed["release_id"])
                self.assertEqual(c._id(d["base"]), d["candidate"]["parent"])
                self.assertEqual(c._id(seed), selection["previous"])
                self.assertEqual(c._id(seed), change["parent"])
                self.assertEqual(c._id(d["candidate"]), change["candidate"])
                self.assertEqual(c._id(d["candidate"]), selection["release_id"])
                self.assertEqual(c._id(p["plan"]), case.pin)
                self.assertEqual(case.pin, change["plan"])
                self.assertEqual(c._id(change), review["change"])
                self.assertEqual(c._id(change), p["report"]["change"])
                self.assertEqual(c._id(p["report"]), review["report"])
                self.assertEqual(c._id(review), selection["review"])
                self.assertEqual(groups.keys(), p["plan"]["groups"].keys())
                self.assertEqual(groups.keys(), p["report"]["groups"].keys())
                mismatch = False
                for trial in review["trials"]:
                    group = trial["group"]
                    mismatch |= trial["finding"] != groups[group]["finding"]
                    for side in ("before", "after"):
                        record = p["report"]["groups"][group][side]
                        self.assertEqual(
                            trial[side], {k: record[k] for k in ("run", "evidence")}
                        )
                self.assertEqual(mismatch, case.expected["error"] == "wrong_finding")
                expected = None if case.expected["error"] else c._id(selection)
                self.assertEqual(case.expected["accepted"], expected)

    def test_external_pin(self):
        case = self.by_name["relaxed plan"]
        p = c.load(case.line)
        self.assertEqual(c._id(p["plan"]), p["learning"]["change"]["plan"])
        self.assertNotEqual(case.pin, c._id(p["plan"]))
        self.assertTrue(all(g["finding"] == "pass" for g in scores(p).values()))
        self.assertEqual(case.expected, dict(error="wrong_plan", accepted=None, groups=None))


def run(command):
    batches = {}
    for case in cases():
        batches.setdefault(case.pin, []).append(case)
    for pin, batch in batches.items():
        c.check(
            command + ["--comparison", pin],
            [v.line for v in batch],
            [v.expected for v in batch],
            timeout=30,
            offline=True,
        )
    total = sum(map(len, batches.values()))
    print(f"Comparison 1 agrees on {total} cases across {len(batches)} plan pins")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--emit"]:
        if sys.argv[2:] not in ([], ["control"], ["service"]):
            raise SystemExit("usage: test_comparison.py --emit [control|service]")
        packet = example(*sys.argv[2:])
        print(c._id(packet["plan"]), file=sys.stderr)
        print(c.dump(packet))
    elif len(sys.argv) > 2 and sys.argv[1] == "--":
        run(sys.argv[2:])
    else:
        unittest.main()
