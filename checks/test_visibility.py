"""Independent labels for guard start times and active observation."""

import re
import unittest
from copy import deepcopy
from itertools import product

from . import conformance as c

USE2 = {name: (lines[0], outputs[0]) for name, _, lines, outputs in c.use2_traces()}
PASS, UNKNOWN, FAIL = "pass", "unknown", "fail"
OTHER = "0" * 64


def candidate(intent):
    return c._id({k: v for k, v in intent.items() if k != "guards"})


def trusted(intent, clock_from=14):
    # Independent requirements for the original writer and its upstream.
    # The published example shares a task record. These variants use two.
    return dict(
        candidate=candidate(intent),
        guards=dict(
            authority=dict(
                source="writer",
                mode="interlock",
                required_from_ns="10",
                basis=c._id(["writer", 10]),
            ),
            clock=dict(
                source="shared.reference",
                mode="invariant",
                required_from_ns=str(clock_from),
                basis=c._id(["shared.reference", clock_from]),
            ),
        ),
    )


def reseal(packet):
    """Keep the internal Use 2 identities consistent, including the actual writer."""
    identity = c._id(packet["intent"])
    packet["actual"]["intent"] = identity
    for check in [packet["first"], *packet["watch"]]:
        check["current"] = identity
        for name, item in check["coverage"].items():
            item["seal"] = c._id(dict(guard=name, intent=identity))


def worst(grades):
    return next(g for g in (FAIL, UNKNOWN, PASS) if g in grades)


def start_case(name, packet, starts, conditions, wire):
    grade = worst(conditions.values())
    first = worst([grade, wire["first"]["verdict"]])
    output = dict(error=None, wire=wire, starts=grade, conditions=conditions, first=first)
    return name, dict(packet=packet, starts=starts), output


def start_cases():
    supplied = c.read("examples/cooperation/visibility-starts.json")
    yield start_case(
        "starts-example",
        supplied["packet"],
        supplied["starts"],
        dict(authority=PASS, clock=PASS),
        USE2["USE2-01"][1],
    )
    # Missing independent evidence never rewrites the original reply or its receipt.
    for name, (raw, wire) in USE2.items():
        if wire["error"] is None:
            packet = c.load(raw)
            unknown = dict.fromkeys(packet["intent"]["guards"], UNKNOWN)
            yield start_case(name, packet, None, unknown, wire)
    for code in ("USE2-05", "USE2-51"):
        raw, wire = USE2[code]
        packet = c.load(raw)
        starts = trusted(packet["intent"])
        starts["candidate"] = OTHER
        yield start_case(
            f"mismatched-{code}", packet, starts, dict(authority=FAIL, clock=FAIL), wire
        )

    for code, need in (("USE2-01", 14), ("USE2-78", 2**53)):
        raw, wire = USE2[code]
        for delta in (-1, 0, 1):
            packet = c.load(raw)
            starts = trusted(packet["intent"], need)
            since = str(need + delta)
            packet["intent"]["guards"]["clock"]["since_ns"] = since
            for check in [packet["first"], *packet["watch"]]:
                check["coverage"]["clock"]["from_ns"] = since
            reseal(packet)
            conditions = dict(authority=PASS, clock=PASS if delta <= 0 else FAIL)
            yield start_case(f"joint-shift-{need}-{delta}", packet, starts, conditions, wire)

    raw, wire = USE2["USE2-01"]
    base = c.load(raw)
    intent = base["intent"]
    both = dict(authority=PASS, clock=PASS)
    for name, field, value, verdict in (
        ("clock", "source", "other", FAIL),
        ("clock", "mode", "interlock", FAIL),
        ("clock", "required_from_ns", "13", FAIL),
        ("clock", "required_from_ns", "50", PASS),
        ("clock", "required_from_ns", "51", FAIL),
        ("clock", "required_from_ns", None, UNKNOWN),
        ("authority", "required_from_ns", "9", FAIL),
        ("authority", "required_from_ns", "11", FAIL),
        ("authority", "required_from_ns", None, UNKNOWN),
        ("authority", "mode", "invariant", FAIL),
        ("clock", "basis", None, UNKNOWN),
        ("authority", "basis", None, UNKNOWN),
    ):
        starts = trusted(intent)
        starts["guards"][name][field] = value
        yield start_case(f"{name}-{field}-{value}", base, starts, both | {name: verdict}, wire)

    for name in both:
        starts = trusted(intent)
        del starts["guards"][name]
        yield start_case(f"missing-{name}", base, starts, both | {name: UNKNOWN}, wire)
    starts = trusted(intent)
    starts["guards"]["camera"] = starts["guards"]["clock"].copy()
    yield start_case("omitted-requirement", base, starts, both | {"camera": FAIL}, wire)
    starts = trusted(intent)
    starts["guards"]["clock"].update(basis=None, source="other")
    yield start_case("missing-and-changed", base, starts, both | {"clock": FAIL}, wire)

    for change in ({"task": "other"}, {"seq": 4}, {"action": OTHER}, {"membership": None}):
        packet = deepcopy(base)
        packet["intent"].update(change)
        reseal(packet)
        yield start_case(
            f"old-{next(iter(change))}",
            packet,
            trusted(intent),
            dict.fromkeys(both, FAIL),
            wire,
        )

    identities = [
        candidate(intent),
        c._id(intent),
        *(intent[k] for k in ("pin", "action", "plan", "membership")),
    ]
    for guard in intent["guards"].values():
        identities.extend([c._id(guard), guard["contract"]])
    for item in base["first"]["coverage"].values():
        identities.extend([item["seal"], item["proof"]])
    for item in base["first"]["facts"].values():
        identities.extend([item["evidence"], item["mapping"]])
    for identity in identities:
        starts = trusted(intent)
        starts["guards"]["clock"]["basis"] = identity
        yield start_case(f"aliased-{identity[:8]}", base, starts, both | {"clock": FAIL}, wire)
    # Later supervision cannot retroactively change the first check.
    starts = trusted(intent)
    starts["guards"]["clock"]["basis"] = base["watch"][0]["coverage"]["clock"]["proof"]
    yield start_case("later-watch", base, starts, both, wire)
    # No report of this mapping reached first use. Its identity still belongs to the task.
    raw, wire = USE2["USE2-70"]
    packet = c.load(raw)
    starts = trusted(packet["intent"])
    starts["guards"]["clock"]["basis"] = packet["intent"]["requirements"]["entry"]["mapping"]
    yield start_case("absent-fact", packet, starts, both | {"clock": FAIL}, wire)


def invalid_starts():
    for raw, reply in USE2.values():
        if reply["error"]:
            yield '{"packet":' + raw + ',"starts":null}'
    packet = c.load(USE2["USE2-01"][0])
    data = dict(packet=packet, starts=trusted(packet["intent"]))
    yield c.dump(data).replace('"starts":', '"starts":null,"starts":', 1)
    for path, value in (
        ("packet", "$delete"),
        ("starts", "$delete"),
        ("grant", True),
        ("starts.candidate", "X" * 64),
        ("starts.guards", "$delete"),
        ("starts.guards.clock.source", "bad token"),
        ("starts.guards.clock.mode", "future"),
        ("starts.guards.clock.basis", "$delete"),
        ("starts.guards.clock.required_from_ns", "$delete"),
        ("starts.guards.clock.contract", OTHER),
        *(("starts.guards.clock.required_from_ns", x) for x in (True, 14, "014", str(1 << 63))),
    ):
        altered = deepcopy(data)
        c._patch(altered, {path: value})
        yield c.dump(altered)


PURPOSES = {"clearance", "hazard_input", "receiver_pose", "static_match"}
MAX_COUNT = (1 << 64) - 1


def original(left=6, right=4):
    streams = {
        k: dict(capture=c._id(["capture", k]), count=n)
        for k, n in (("left", left), ("right", right))
    }
    source = dict(
        world="simulation",
        run="pair",
        clock="plant",
        clock_epoch=3,
        observer="A",
        subject="B",
        pin=c._id("pin"),
        frame="laser",
        calibration=c._id("calibration"),
        raw=c._id("bundle"),
        lower_ns="10",
        upper_ns="15",
        until_ns="70",
        streams=streams,
    )
    return dict(source=source, steps=[], now_ns="40")


def derive(data, left=(), right=(), until="60"):
    root = c._id(data["source"])
    parent = c._id(data["steps"][-1]) if data["steps"] else root
    step = dict(
        parent=parent,
        output=c._id(["view", parent]),
        method=c._id("mask"),
        relative=dict(on=root, state=PASS, proof=c._id(["alignment", root])),
        until_ns=until,
        removed=dict(left=list(left), right=list(right)),
    )
    data["steps"].append(step)
    return step


def view_case(name, data, grade):
    """Deduct original indices exactly once. No derivation can recover raw-only purposes."""
    source = data["source"]
    root = tip = c._id(source)
    sizes = {k: s["count"] for k, s in source["streams"].items()}
    remaining = total = sum(sizes.values())
    removed = {k: set() for k in sizes}
    history = []
    for step in data["steps"]:
        before = remaining
        tip = c._id(step)
        for k, indices in step["removed"].items():
            removed[k].update(indices)
        remaining = total - sum(map(len, removed.values()))
        history.append(
            dict(tip=tip, before=before, removed=before - remaining, after=remaining)
        )
    streams = {k: dict(original=n, remaining=n - len(removed[k])) for k, n in sizes.items()}
    allowed = {"static_match"} if grade == PASS else set()
    if not history:
        allowed.add("hazard_input")
    result = dict(
        error=None,
        root=root,
        tip=tip,
        original=total,
        remaining=remaining,
        streams=streams,
        history=history,
        match=grade,
        allowed=sorted(allowed),
        forbidden=sorted(PURPOSES - allowed),
    )
    return name, data, result


def view_cases():
    yield view_case("view-example", c.read("examples/cooperation/visibility-view.json"), PASS)
    for derived in (False, True):
        end = 60 if derived else 70
        for now in (14, 15, end - 1, end):
            data = original()
            if derived:
                derive(data)
            data["now_ns"] = str(now)
            yield view_case(f"edge-{derived}-{now}", data, PASS if 15 <= now < end else UNKNOWN)
    yield view_case("empty-raw", original(0, 0), UNKNOWN)
    data = original()
    derive(data, range(6), range(4))
    yield view_case("empty-derived", data, UNKNOWN)
    data = original(MAX_COUNT - 1, 1)
    derive(data, [MAX_COUNT - 2], [0])
    yield view_case("wide-index", data, PASS)
    for i, (before, after) in enumerate(product((PASS, FAIL, UNKNOWN), repeat=2)):
        data = original()
        derive(data, [0, 3, 4], [2])["relative"]["state"] = before
        # Index 5 still addresses the sixth original point although only three remain.
        derive(data, [5], [0], until="51")["relative"]["state"] = after
        yield view_case(f"history-{i}", data, worst([before, after]))
    for field, value, grade in (("on", OTHER, FAIL), ("proof", None, UNKNOWN)):
        data = original()
        derive(data, [1])["relative"][field] = value
        derive(data, [2])
        yield view_case(field, data, grade)
    data = original()
    first = derive(data, [1])
    later = derive(data, [2])
    later["relative"]["proof"] = c._id("second alignment")
    later["method"] = first["relative"]["proof"]
    yield view_case("proof-as-method", data, FAIL)
    for key in ("raw", "pin", "calibration", "capture", "method", "parent", "output", "root"):
        data = original()
        first = derive(data, [1])
        step = derive(data, [2])
        aliases = dict(
            data["source"],
            capture=data["source"]["streams"]["left"]["capture"],
            method=step["method"],
            parent=step["parent"],
            output=first["output"],
            root=first["parent"],
        )
        step["relative"]["proof"] = aliases[key]
        data["now_ns"] = "70"
        yield view_case(f"reused-{key}", data, FAIL)


def invalid_view():
    data = original()
    first = derive(data, [0, 3], [1])
    later = derive(data, [2], [3])
    later["relative"]["proof"] = c._id("second alignment")
    yield c.dump(data).replace('"steps":', '"steps":[],"steps":', 1)
    for field, value in (
        ("grant", True),
        ("source.subject", "A"),
        ("source.pin", data["source"]["raw"]),
        ("source.pin", data["source"]["calibration"]),
        ("source.raw", data["source"]["calibration"]),
        ("source.streams", {}),
        ("source.streams.left.count", True),
        ("source.streams.left.count", MAX_COUNT + 1),
        ("source.streams.right.capture", data["source"]["streams"]["left"]["capture"]),
        ("source.streams.left.capture", data["source"]["raw"]),
        ("source.lower_ns", "16"),
        ("source.until_ns", "15"),
        ("steps.1.parent", first["parent"]),
        ("steps.1.until_ns", "61"),
        ("steps.1.until_ns", "15"),
        ("steps.1.removed.left", "$delete"),
        ("steps.1.removed.extra", []),
        ("steps.1.removed.left", [1, 1]),
        ("steps.1.removed.left", [2, 1]),
        ("steps.1.removed.left", [0]),
        ("steps.1.removed.right", [4]),
        ("steps.1.relative.proof", "$delete"),
        ("steps.1.relative.write", False),
        ("steps.1.output", first["output"]),
        ("steps.1.output", first["method"]),
        ("steps.1.output", data["source"]["raw"]),
        ("steps.1.output", c._id(first)),
        ("steps.1.output", first["relative"]["proof"]),
        ("steps.1.output", later["relative"]["proof"]),
    ):
        changed = original() if field.startswith("source.") else deepcopy(data)
        c._patch(changed, {field: value})
        yield c.dump(changed)
    yield c.dump(original(MAX_COUNT, 1))


DECLINED = (PASS, PASS, "declined")
CLAIMED = (PASS, PASS, "claimed")
UNCERTAIN = (PASS, PASS, "unknown")
MISSING = (UNKNOWN,) * 4
PATH = ("stop", "exit", "recheck")


def active_case(name, row, attempts=(DECLINED, CLAIMED), tail=(PASS,) * 4):
    """Each stage is labelled in the cases, including unknown responses and missing suffixes."""
    stopped, exit_grade, own, recovered = tail
    holder = None
    reports = []
    for attempt, (fact, suggestion, status) in zip(row["attempts"], attempts, strict=True):
        reports.append(dict(fact=fact, suggestion=suggestion, order=status))
        if status in {"claimed", "unknown"}:
            holder = attempt["helper"]
    output = dict(
        error=None,
        holder=holder,
        held=holder is not None and exit_grade != PASS,
        attempts=reports,
        stopped=stopped,
        exit=exit_grade,
        own=own,
        recovered=recovered,
    )
    return name, row, output


def relink(row, stale=None):
    """After a single mutation repair all other links, so later stages isolate that fault."""
    for attempt in row["attempts"]:
        parent = row["request"]
        for stage in ("fact", "suggestion", "order"):
            if (event := attempt[stage]) is None:
                break
            if event is not stale:
                event["on"] = c._id(parent)
            parent = event
    for stage in PATH:
        if (event := row[stage]) is None:
            return
        if event is not stale:
            event["on"] = c._id(parent)
        parent = event


def active_cases():
    base = c.read("examples/cooperation/visibility-example.json")
    q = base["request"]
    at = int(q["until_ns"])
    lost = q["loss"]
    yield active_case("active-example", base)
    # Only a refusal or a confirmed absence of an order permits another helper.
    for size in range(3):
        row = deepcopy(base)
        row["attempts"] = row["attempts"][:size]
        row.update(dict.fromkeys(PATH))
        yield active_case(f"attempts-{size}", row, (DECLINED, CLAIMED)[:size], MISSING)
    for size in (1, 2):
        row = deepcopy(base)
        row.update(dict.fromkeys(PATH[size:]))
        yield active_case(f"prefix-{size}", row, tail=(PASS,) * size + MISSING[size:])
    for size in range(3):
        row = deepcopy(base)
        row["attempts"][0].update(dict.fromkeys(("fact", "suggestion", "order")[size:]))
        first = (PASS if size >= 1 else UNKNOWN, PASS if size >= 2 else UNKNOWN, "none")
        yield active_case(f"unused-{size}", row, (first, CLAIMED))
    row = deepcopy(base)
    row["attempts"][1]["order"]["status"] = "declined"
    row.update(dict.fromkeys(PATH))
    yield active_case("both-refused", row, (DECLINED, DECLINED), MISSING)
    row = deepcopy(row)
    row["attempts"][1]["order"]["proof"] = None
    yield active_case("unconfirmed-refusal", row, (DECLINED, UNCERTAIN), MISSING)

    # The second helper cannot recycle even a rejected binding as fresh evidence.
    for key in ("pin", "on"):
        row = deepcopy(base)
        first, second = row["attempts"]
        first.update(suggestion=None, order=None)
        first["fact"][key] = second["fact"]["proof"] = OTHER
        relink(row, first["fact"])
        attempts = ((FAIL, UNKNOWN, "none"), (FAIL, FAIL, "unknown"))
        yield active_case(f"reuse-rejected-{key}", row, attempts, MISSING)

    # A non-null intent to occupy with uncertain receipt still blocks the route.
    attempt = base["attempts"][1]
    for stage, field, value, grade in (
        ("fact", "on", OTHER, FAIL),
        ("fact", "pin", OTHER, FAIL),
        ("fact", "proof", None, UNKNOWN),
        ("fact", "proof", lost, FAIL),
        ("fact", "until_ns", str(at + 1), FAIL),
        ("fact", "at_ns", str(int(base["attempts"][0]["order"]["at_ns"]) - 1), FAIL),
        ("suggestion", "state", FAIL, FAIL),
        ("suggestion", "proof", None, UNKNOWN),
        ("suggestion", "proof", base["attempts"][0]["order"]["proof"], FAIL),
        ("suggestion", "until_ns", str(int(attempt["fact"]["until_ns"]) + 1), FAIL),
        ("order", "proof", None, UNKNOWN),
        ("order", "pin", OTHER, UNKNOWN),
        ("order", "status", "unknown", UNKNOWN),
        ("order", "at_ns", attempt["suggestion"]["until_ns"], UNKNOWN),
    ):
        row = deepcopy(base)
        event = row["attempts"][1][stage]
        event[field] = value
        relink(row, event if field == "on" else None)
        result = (
            grade if stage == "fact" else PASS,
            grade if stage != "order" else PASS,
            "unknown",
        )
        yield active_case(f"terminal-{stage}-{field}-{value}", row, (DECLINED, result), MISSING)
    for i, stage in enumerate(PATH):
        for field, value, grade in (
            ("on", OTHER, FAIL),
            ("source", "wrong", FAIL),
            ("proof", None, UNKNOWN),
            ("proof", lost, FAIL),
            ("state", FAIL, FAIL),
        ):
            row = deepcopy(base)
            event = row[stage]
            event[field] = value
            relink(row, event if field == "on" else None)
            prefix = i + int(stage == "recheck" and field in {"proof", "state"})
            yield active_case(
                f"{stage}-{field}-{value}", row, tail=(PASS,) * prefix + (grade,) * (4 - prefix)
            )
    row = deepcopy(base)
    row["stop"]["state"] = FAIL
    row.update(exit=None, recheck=None)
    yield active_case("failed-stop-only", row, tail=(FAIL, UNKNOWN, UNKNOWN, UNKNOWN))
    row = deepcopy(base)
    row["stop"]["at_ns"] = str(at)
    row["exit"]["at_ns"] = str(at + 1)
    row["recheck"] = None
    relink(row)
    yield active_case("late-exit", row, tail=(PASS, PASS, UNKNOWN, UNKNOWN))
    row = deepcopy(base)
    row["recheck"]["at_ns"] = str(at)
    yield active_case("late-recheck", row, tail=(PASS, PASS, FAIL, FAIL))

    own = base["recheck"]
    first, second = q["needs"][:2]
    other = own["observations"][second]
    for field, value, grade in (
        ("lower_ns", base["exit"]["at_ns"], FAIL),
        ("lower_ns", str(int(base["exit"]["at_ns"]) + 1), PASS),
        ("upper_ns", own["at_ns"], PASS),
        ("upper_ns", str(int(own["at_ns"]) + 1), FAIL),
        ("state", UNKNOWN, UNKNOWN),
        ("state", FAIL, FAIL),
        ("raw", None, UNKNOWN),
        ("raw", other["raw"], FAIL),
        ("raw", attempt["fact"]["proof"], FAIL),
        ("raw", c._id(base["exit"]), FAIL),
    ):
        row = deepcopy(base)
        row["recheck"]["observations"][first][field] = value
        yield active_case(f"observation-{field}-{value}", row, tail=(PASS, PASS, grade, grade))
    row = deepcopy(base)
    del row["recheck"]["observations"][second]
    yield active_case("missing-stream", row, tail=(PASS, PASS, UNKNOWN, UNKNOWN))
    row = deepcopy(base)
    row["recheck"]["proof"] = other["raw"]
    yield active_case("raw-is-not-review", row, tail=(PASS, PASS, PASS, FAIL))


def invalid_active():
    data = c.read("examples/cooperation/visibility-example.json")
    q = data["request"]
    yield c.dump(data).replace('"exit":', '"exit":null,"exit":', 1)
    for path, value in (
        ("write", True),
        ("recheck", "$delete"),
        ("request.helpers", {}),
        ("request.helpers.D", q["helpers"]["E"]),
        ("request.helpers.D", q["loss"]),
        ("request.requester", "D"),
        ("request.needs", []),
        ("request.needs", q["needs"] * 2),
        ("request.opened_ns", q["until_ns"]),
        ("attempts.0.helper", "E"),
        ("attempts.0.helper", "missing"),
        ("attempts.0.fact", None),
        ("attempts.1.suggestion", None),
        ("attempts.0.order.status", "unknown"),
        ("attempts.0.order.status", "claimed"),
        ("attempts.0.order.proof", None),
        ("attempts.1.fact.until_ns", data["attempts"][1]["fact"]["at_ns"]),
        ("attempts.1.order", None),
        ("attempts.1.order.status", "none"),
        ("stop", None),
        ("exit", None),
        ("stop.state", True),
        ("exit.at_ns", "02"),
        ("recheck.observations.extra", next(iter(data["recheck"]["observations"].values()))),
        ("recheck.observations.qr.upper_ns", "0"),
    ):
        changed = deepcopy(data)
        c._patch(changed, {path: value})
        yield c.dump(changed)


class GuardStarts(unittest.TestCase):
    def test_task_reference_and_wire_are_bound_separately(self):
        row = c.read("examples/cooperation/visibility-starts.json")
        intent = row["packet"]["intent"]
        self.assertEqual(row["packet"], c.load(USE2["USE2-01"][0]))
        self.assertEqual(row["starts"]["candidate"], candidate(intent))
        self.assertNotEqual(row["starts"]["candidate"], c._id(intent))
        for name, independent in row["starts"]["guards"].items():
            actual = intent["guards"][name]
            self.assertEqual(independent["source"], actual["source"])
            self.assertEqual(independent["mode"], actual["mode"])
            self.assertEqual(independent["required_from_ns"], actual["since_ns"])
            self.assertNotIn(independent["basis"], c.dump(row["packet"]))

    def test_independent_start_even_after_resealing(self):
        for name, row, want in start_cases():
            if not name.startswith("joint-shift-"):
                continue
            with self.subTest(name=name):
                packet, starts = row["packet"], row["starts"]
                intent = packet["intent"]
                self.assertEqual(starts["candidate"], candidate(intent))
                self.assertEqual(c._id(intent), packet["actual"]["intent"])
                since = int(intent["guards"]["clock"]["since_ns"])
                required = int(starts["guards"]["clock"]["required_from_ns"])
                self.assertEqual(want["first"] == PASS, since <= required)
                self.assertEqual(
                    want["wire"]["actual"], dict(state="written", reason="confirmed")
                )
                for check in [packet["first"], *packet["watch"]]:
                    self.assertEqual(int(check["coverage"]["clock"]["from_ns"]), since)

    def test_missing_reference_preserves_every_valid_use_record(self):
        for name, row, want in start_cases():
            if row["starts"] is None:
                self.assertEqual(want["wire"], USE2[name][1])
                self.assertEqual(want["starts"], UNKNOWN)
                self.assertNotEqual(want["first"], PASS)


class ViewLabels(unittest.TestCase):
    def test_retained_indices_and_allowed_uses(self):
        for name, data, want in view_cases():
            with self.subTest(name=name):
                allowed = set(want["allowed"])
                self.assertEqual(allowed | set(want["forbidden"]), PURPOSES)
                self.assertTrue(allowed.isdisjoint({"clearance", "receiver_pose"}))
                self.assertEqual("hazard_input" in allowed, not data["steps"])
                self.assertEqual("static_match" in allowed, want["match"] == PASS)
                parent = want["root"]
                n = want["original"]
                for step, change in zip(data["steps"], want["history"], strict=True):
                    self.assertEqual(step["parent"], parent)
                    self.assertEqual(change["before"], n)
                    n -= sum(map(len, step["removed"].values()))
                    self.assertEqual(change["after"], n)
                    parent = c._id(step)
                self.assertEqual((parent, n), (want["tip"], want["remaining"]))

    def test_two_masks_share_one_original_alignment(self):
        _, data, want = next(view_cases())
        first, second = data["steps"]
        self.assertEqual(first["relative"], second["relative"])
        self.assertEqual(first["relative"]["on"], c._id(data["source"]))
        self.assertEqual(first["removed"], dict(front=[1], rear=[0, 2]))
        self.assertEqual(second["removed"], dict(front=[3], rear=[]))
        self.assertEqual([h["after"] for h in want["history"]], [4, 3])
        self.assertEqual(want["allowed"], ["static_match"])

    def test_indices_remain_in_original_coordinates(self):
        _, data, want = next(row for row in view_cases() if row[0] == "history-0")
        second = data["steps"][1]
        self.assertEqual(second["relative"]["on"], c._id(data["source"]))
        self.assertEqual(second["removed"]["left"], [5])
        self.assertEqual(want["streams"]["left"], dict(original=6, remaining=2))
        self.assertEqual(want["allowed"], ["static_match"])


class Visibility(unittest.TestCase):
    def test_guide_links_all_three_examples(self):
        root = c.ROOT / "examples/cooperation"
        guide = (root / "visibility.md").read_text(encoding="utf-8")
        links = set(re.findall(r"\]\(([^)#]+)", guide))
        examples = {f"visibility-{name}.json" for name in ("example", "view", "starts")}
        self.assertLessEqual(examples | {"../../checks/test_visibility.py"}, links)
        for target in links:
            if "://" not in target:
                self.assertTrue((root / target).is_file(), target)

    def test_helper_and_local_confirmation_have_different_sources(self):
        row = c.read("examples/cooperation/visibility-example.json")
        q = row["request"]
        restored = deepcopy(row)
        relink(restored)
        self.assertEqual(row, restored)
        self.assertEqual(
            [a["order"]["status"] for a in row["attempts"]], ["declined", "claimed"]
        )
        self.assertEqual(row["exit"]["source"], q["verifier"])
        self.assertEqual(row["stop"]["source"], q["verifier"])
        local = row["recheck"]
        self.assertEqual(local["source"], q["requester"])
        self.assertEqual(set(q["needs"]), local["observations"].keys())
        for capture in local["observations"].values():
            self.assertTrue(
                int(row["exit"]["at_ns"])
                < int(capture["lower_ns"])
                <= int(capture["upper_ns"])
                <= int(local["at_ns"])
                < int(q["until_ns"])
            )
        _, view, _ = next(view_cases())
        source = view["source"]
        self.assertEqual(source["pin"], q["helpers"][source["observer"]])
        self.assertEqual(source["subject"], q["requester"])
        for key in ("world", "run", "clock", "clock_epoch"):
            self.assertEqual(source[key], q[key])
        self.assertEqual(view["now_ns"], row["attempts"][1]["fact"]["at_ns"])

    def test_no_inferred_exit_or_recovery(self):
        for name, row, result in active_cases():
            with self.subTest(name=name):
                if result["holder"] and result["exit"] != PASS:
                    self.assertTrue(result["held"])
                if result["recovered"] == PASS:
                    self.assertEqual(
                        [result[k] for k in ("stopped", "exit", "own")], [PASS] * 3
                    )
                    self.assertIsNotNone(row["recheck"])
                if row["recheck"] is None:
                    self.assertEqual(result["recovered"], UNKNOWN)
