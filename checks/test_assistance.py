"""Offline cross-record checks for one asynchronous request. No framework dependency."""

import re
import unittest
from copy import deepcopy
from itertools import pairwise, product

from . import conformance as c

SAMPLE = c.read("examples/cooperation/assistance-example.json")
USE = c.read("profiles/execution/use-v2.json")
MEMBERSHIP = c.read("profiles/runtime/membership-v1.json")
OTHER = "b" * 64
REQUEST_REFERENCES = ("read_pin", "route", "mapping")


def read_sources(q, r):
    old = {c._id(q), *(q[key] for key in REQUEST_REFERENCES)}
    for record in (r["remote"], r["local"]):
        old.update((record["raw"], c._id(record)))
    return old


def read_ok(q, r):
    """Check the two pipelines separately until the later input can be registered."""
    if not r or any(r[k] is None for k in ("mapping", "bound_ns", "used_ns", "proof")):
        return False
    if (r["request"], r["pin"], r["mapping"]) != (c._id(q), q["read_pin"], q["mapping"]):
        return False
    remote, local = r["remote"], r["local"]
    if remote["raw"] == local["raw"] or r["proof"] in read_sources(q, r):
        return False
    for sample in (remote, local):
        if not (
            int(q["accepted_ns"])
            <= int(sample["lower_ns"])
            <= int(sample["upper_ns"])
            <= int(sample["processed_ns"])
        ):
            return False
    check = int(r["check_ns"])
    latest_use = check + int(r["bound_ns"])
    oldest = min(int(x["lower_ns"]) for x in (remote, local))
    return (
        r["seen"] == r["live"] == "pass"
        and int(remote["processed_ns"]) <= int(r["sent_ns"]) <= int(r["arrived_ns"])
        and max(int(r["arrived_ns"]), int(local["processed_ns"]))
        <= int(r["registered_ns"])
        <= int(r["ready_ns"])
        <= min(check, int(q["ready_by_ns"]))
        and check
        <= int(r["checked_ns"])
        <= int(r["used_ns"])
        <= latest_use
        <= int(q["decision_ns"])
        and latest_use < min(int(q["until_ns"]), oldest + int(q["ttl_ns"]))
    )


def custody_ok(data):
    """A closed interval union must cover the entire handoff, including both ends."""
    q, r, record = data["request"], data["read"], data["custody"]
    if not read_ok(q, r) or not record or not record["segments"]:
        return False
    if record["keeper"] != q["keeper"] or record["conclusion"] != c._id(r):
        return False
    required = data["action"]["first"]["at_ns"] if data["action"] else q["decision_ns"]
    segments = record["segments"]
    proofs = {s["proof"] for s in segments}
    reserved = read_sources(q, r) | {r["proof"], c._id(r), *map(c._id, segments)}
    if (
        None in proofs
        or len(proofs) != len(segments)
        or proofs.intersection(reserved)
        or any(s["state"] != "pass" for s in segments)
    ):
        return False
    spans = [(int(s["from_ns"]), int(s["through_ns"])) for s in segments]
    if spans[0][0] != int(r["used_ns"]) or any(
        a[0] > b[0] or a[1] > b[1] for a, b in pairwise(spans)
    ):
        return False
    end = spans[0][0]
    for start, stop in spans:
        if start > end or stop < start:
            return False
        end = max(end, stop)
    return end == int(required) == int(record["through_ns"])


def relink_action(data):
    """Seal an intentionally modified intent. Do not repair the cross-record claim under test."""
    action = data["action"]
    key = c._id(action["intent"])
    action["first"]["current"] = action["actual"]["intent"] = data["outcome"]["intent"] = key
    for name, coverage in action["first"]["coverage"].items():
        coverage["seal"] = c._id({"guard": name, "intent": key})


def use_answer(first="ok", write="confirmed", condition=None, next_ns="320000000"):
    """Expand hand-labelled answers for the fixed Use 2 fixture."""
    grade = next(k for k, choices in USE["reasons"].items() if first in choices)
    state = next(k for k, choices in USE["write_reasons"].items() if write in choices)
    check = dict(
        open=True,
        verdict=grade,
        reason=first,
        condition=condition,
        next_ns=next_ns if grade == "pass" else None,
    )
    return dict(error=None, first=check, actual=dict(state=state, reason=write), watch=[])


def expected(
    data,
    *,
    read="pass",
    custody="pass",
    admitted="pass",
    verified="pass",
    channel="released",
    action=None,
):
    """Keep the endpoint report even if the additional read or custody checks veto progress."""
    if data["read"] is None:
        read = "unknown"
    if read != "pass" or data["custody"] is None:
        custody = "unknown"
    if data["action"] is None:
        admitted = "unknown"
    elif custody != "pass":
        admitted = "fail" if "fail" in (read, custody) else "unknown"
    if admitted != "pass" or data["outcome"] is None:
        verified = "unknown"
    return dict(
        error=None,
        read=read,
        custody=custody,
        admission=admitted,
        outcome=verified,
        conclusion=c._id(data["read"]) if read == "pass" else None,
        channel=channel if data["channel"] else "unknown",
        action=(action or use_answer()) if data["action"] else None,
    )


def snapshots():
    """All combinations of unavailable optional records. The request is always retained."""
    parts = ("read", "custody", "action", "outcome", "channel")
    for mask in product((0, 1), repeat=len(parts)):
        data = deepcopy(SAMPLE)
        for part, present in zip(parts, mask, strict=True):
            if not present:
                data[part] = None
        if data["custody"] and not data["action"]:
            hold = data["custody"]
            hold["through_ns"] = hold["segments"][-1]["through_ns"] = data["request"][
                "decision_ns"
            ]
        yield f"parts-{mask}", data, expected(data)


def read_cases():
    for owner, field, value, grade in (
        ("request", "ready_by_ns", "249000000", "pass"),
        ("request", "ready_by_ns", "248999999", "unknown"),
        ("request", "until_ns", "272000000", "unknown"),
        ("request", "decision_ns", "271999999", "unknown"),
        ("request", "decision_ns", "272000000", "pass"),
        ("request", "ttl_ns", "234000000", "unknown"),
        ("request", "ttl_ns", "234000001", "pass"),
        ("remote", "lower_ns", "999999", "unknown"),
        ("remote", "upper_ns", "192000001", "unknown"),
        ("local", "lower_ns", "204000001", "unknown"),
        ("local", "processed_ns", "224000001", "unknown"),
        ("local", "raw", SAMPLE["read"]["remote"]["raw"], "fail"),
        ("read", "sent_ns", "191999999", "unknown"),
        ("read", "arrived_ns", "194999999", "unknown"),
        ("read", "registered_ns", "215999999", "unknown"),
        ("read", "ready_ns", "223999999", "unknown"),
        ("read", "check_ns", "248999999", "unknown"),
        ("read", "checked_ns", "269999999", "unknown"),
        ("read", "used_ns", "270999999", "unknown"),
        ("read", "used_ns", "272000000", "pass"),
        ("read", "used_ns", "272000001", "unknown"),
        ("read", "bound_ns", "3000000", "unknown"),
        ("read", "seen", "fail", "fail"),
        ("read", "live", "unknown", "unknown"),
        ("read", "request", OTHER, "fail"),
        ("read", "mapping", OTHER, "unknown"),
        ("read", "pin", OTHER, "fail"),
        ("read", "proof", c._id(SAMPLE["read"]["local"]), "fail"),
        *(("read", "proof", SAMPLE["request"][k], "fail") for k in REQUEST_REFERENCES),
        *(("read", k, None, "unknown") for k in ("bound_ns", "used_ns", "mapping", "proof")),
    ):
        data = deepcopy(SAMPLE)
        if field not in ("seen", "live"):
            data.update(custody=None, action=None, outcome=None, channel=None)
        (data if owner in data else data["read"])[owner][field] = value
        if owner == "request":
            data["read"]["request"] = c._id(data["request"])
        yield f"{owner}.{field}={value}", data, expected(data, read=grade)


def custody_cases():
    for part, field, value, grade in (
        (0, "from_ns", "271000001", "unknown"),
        (0, "through_ns", "279999999", "unknown"),
        (1, "from_ns", "279999999", "pass"),
        (1, "through_ns", "309999999", "unknown"),
        (1, "proof", None, "unknown"),
        (1, "proof", SAMPLE["custody"]["segments"][0]["proof"], "fail"),
        (0, "proof", c._id(SAMPLE["custody"]["segments"][1]), "fail"),
        (1, "proof", c._id(SAMPLE["custody"]["segments"][0]), "fail"),
        (1, "proof", SAMPLE["read"]["proof"], "fail"),
        (1, "proof", c._id(SAMPLE["read"]), "fail"),
        *((1, "proof", SAMPLE["request"][k], "fail") for k in REQUEST_REFERENCES),
        (0, "state", "fail", "fail"),
        (1, "state", "unknown", "unknown"),
        (None, "through_ns", "310000001", "unknown"),
        (None, "keeper", "another", "fail"),
        (None, "conclusion", OTHER, "fail"),
        (None, "segments", [], "unknown"),
    ):
        data = deepcopy(SAMPLE)
        hold = data["custody"]
        (hold if part is None else hold["segments"][part])[field] = value
        data["action"]["first"]["coverage"]["custody"]["proof"] = c._id(hold)
        yield f"custody.{part}.{field}={value}", data, expected(data, custody=grade)
    for start, end, ok in ((275, 279, False), (275, 280, True), (281, 285, False)):
        data = deepcopy(SAMPLE)
        hold = data["custody"]
        hold["segments"].insert(
            1,
            dict(
                from_ns=str(start * 1000000),
                through_ns=str(end * 1000000),
                state="pass",
                proof=OTHER,
            ),
        )
        data["action"]["first"]["coverage"]["custody"]["proof"] = c._id(hold)
        yield (
            f"custody-middle-{start}-{end}",
            data,
            expected(data, custody="pass" if ok else "unknown"),
        )


def channel_cases():
    # Fixed Membership 1 history: join, bind, retire, release.
    for size, state in ((1, "unknown"), (2, "held"), (3, "held")):
        data = deepcopy(SAMPLE)
        del data["channel"]["events"][size:]
        yield f"history-{size}", data, expected(data, channel=state)
    for change in (
        "wrong_pin",
        "early",
        "expired",
        "missing",
        "unknown",
        "read_proof",
        "same_proof",
    ):
        data = deepcopy(SAMPLE)
        _, _, retire, release = data["channel"]["events"]
        if change == "wrong_pin":
            release["pin"] = OTHER
        elif change == "early":
            release["sampled_ns"] = retire["at_ns"]
        elif change == "expired":
            release["until_ns"] = release["at_ns"]
        elif change == "missing":
            release["members"] = {}
        elif change == "unknown":
            release["clear"] = "unknown"
        elif change == "read_proof":
            release["claims"]["aisle"] = data["read"]["proof"]
        else:
            release["claims"]["aisle"] = release["members"]["car.D"]
        yield change, data, expected(data, channel="held")
    data = deepcopy(SAMPLE)
    data["channel"]["scope"]["clock_epoch"] += 1
    yield "unrelated_scope", data, expected(data, channel="unknown")
    # A replacement can join before the retired instance has cleared the site.
    for settled in (False, True):
        data = deepcopy(SAMPLE)
        events = data["channel"]["events"]
        join, _, retire, release = events
        leave = dict(
            op="leave",
            scope=join["scope"],
            member=join["member"],
            incarnation=1,
            at_ns=retire["at_ns"],
        )
        events[2:] = [leave, dict(join, incarnation=2, at_ns="891000000")]
        if settled:
            events.append(release)
        yield (
            f"replacement-{settled}",
            data,
            expected(data, channel="released" if settled else "held"),
        )
    # A later occupant is not a reason to undo the previous independent release.
    data = deepcopy(SAMPLE)
    events = data["channel"]["events"]
    next_job = deepcopy(events[1])
    next_job["at_ns"] = "901000000"
    next_job["selection"]["job"] = "later"
    events.append(next_job)
    yield "later_job", data, expected(data)


def action_cases():
    for field in ("member", "task", "run", "clock", "clock_epoch", "accepted_ns"):
        data = deepcopy(SAMPLE)
        act = data["action"]
        if field == "accepted_ns":
            act["intent"][field] = "299999999"
            act["intent"]["guards"]["authority"]["since_ns"] = act["intent"][field]
            act["first"]["coverage"]["authority"]["from_ns"] = act["intent"][field]
        else:
            act["intent"][field] = 6 if field == "clock_epoch" else "another"
        relink_action(data)
        yield f"intent.{field}", data, expected(data, admitted="fail")
    for field, source in (
        *product(("pin", "membership"), ("read_pin", "route")),
        ("resource", "channel"),
    ):
        data = deepcopy(SAMPLE)
        data["action"]["intent"][field] = data["request"][source]
        relink_action(data)
        yield f"borrowed-{field}-{source}", data, expected(data, admitted="fail")
    for change in ("contract", "source", "custody_proof", "old_image"):
        data = deepcopy(SAMPLE)
        act = data["action"]
        if change == "custody_proof":
            act["first"]["coverage"]["custody"]["proof"] = OTHER
        elif change == "old_image":
            act["first"]["facts"]["station"]["evidence"] = data["read"]["remote"]["raw"]
        else:
            act["intent"]["guards"]["custody"][change] = OTHER
        relink_action(data)
        yield change, data, expected(data, admitted="fail")
    for fault, answer in (
        ("lost", use_answer("guard_lost", "denied", "custody")),
        ("no_margin", use_answer("guard_uncovered", "denied", "custody")),
        ("no_fact", use_answer("missing", "denied", "station")),
        ("old_time", use_answer("unavailable", "denied", "station")),
        ("revoked", use_answer("revoked", "denied")),
    ):
        data = deepcopy(SAMPLE)
        first = data["action"]["first"]
        if fault == "lost":
            first["coverage"]["custody"]["intact"] = "fail"
        elif fault == "no_margin":
            first["coverage"]["custody"]["protected_until_ns"] = "312000000"
        elif fault == "no_fact":
            first["facts"] = {}
        elif fault == "old_time":
            first["facts"]["station"]["lower_ns"] = data["read"]["remote"]["lower_ns"]
        else:
            first["authority"] = "fail"
        yield fault, data, expected(data, admitted=answer["first"]["verdict"], action=answer)
    for write in ("withheld", "outside_bound", "interrupted", "untimed"):
        data = deepcopy(SAMPLE)
        actual = data["action"]["actual"]
        if write == "withheld":
            actual.update(written=False, at_ns=None)
        elif write == "outside_bound":
            actual["at_ns"] = "312000001"
        elif write == "interrupted":
            actual["intact"] = "fail"
        else:
            actual["at_ns"] = None
        yield write, data, expected(data, verified="unknown", action=use_answer(write=write))
    data = deepcopy(SAMPLE)
    data["action"]["actual"] = None
    yield (
        "no_actual",
        data,
        expected(data, verified="unknown", action=use_answer(write="unobserved")),
    )


def outcome_cases():
    for key, value, grade in (
        ("sampled_ns", "312999999", "unknown"),
        ("sampled_ns", "313000000", "pass"),
        ("request", OTHER, "unknown"),
        ("intent", OTHER, "unknown"),
        ("proof", None, "unknown"),
        ("proof", SAMPLE["read"]["local"]["raw"], "unknown"),
        ("proof", SAMPLE["read"]["proof"], "unknown"),
        ("proof", SAMPLE["custody"]["segments"][1]["proof"], "unknown"),
        ("proof", SAMPLE["action"]["actual"]["proof"], "unknown"),
        ("state", "unknown", "unknown"),
        ("state", "fail", "fail"),
    ):
        data = deepcopy(SAMPLE)
        data["outcome"][key] = value
        yield f"outcome.{key}={value}", data, expected(data, verified=grade)
    for interval in (3000000, 3000001):
        data = deepcopy(SAMPLE)
        data["action"]["intent"]["watch_ns"] = str(interval)
        relink_action(data)
        answer = use_answer(next_ns=str(310000000 + interval))
        yield (
            f"watch={interval}",
            data,
            expected(data, verified="pass" if interval > 3000000 else "unknown", action=answer),
        )
    data = deepcopy(SAMPLE)
    watch = deepcopy(data["action"]["first"])
    watch.update(at_ns="312000000", authority="fail")
    for coverage in watch["coverage"].values():
        coverage["through_ns"] = watch["at_ns"]
    data["action"]["watch"].append(watch)
    answer = use_answer()
    answer["watch"].append(use_answer("revoked")["first"])
    yield "failed_watch", data, expected(data, verified="unknown", action=answer)


def archive_digests(node):
    """Collect existing references and hashes of whole records before checking a new proof."""
    if isinstance(node, dict):
        yield c._id(node)
        for item in node.values():
            yield from archive_digests(item)
    elif isinstance(node, list):
        for item in node:
            yield from archive_digests(item)
    elif isinstance(node, str) and re.fullmatch("[0-9a-f]{64}", node):
        yield node


def proof_cases():
    intent = SAMPLE["action"]["intent"]
    reserved = {
        k: c._id(SAMPLE[k]) for k in ("request", "read", "custody", "action", "outcome")
    }
    reserved["actual"] = c._id(SAMPLE["action"]["actual"])
    reserved.update({f"intent-{k}": intent[k] for k in ("pin", "plan", "membership", "action")})
    reserved["guard-contract"] = intent["guards"]["authority"]["contract"]
    reserved["mapping"] = intent["requirements"]["station"]["mapping"]
    for stage, (source, proof) in product(("outcome", "release"), reserved.items()):
        if stage == source:
            continue
        data = deepcopy(SAMPLE)
        if stage == "outcome":
            data["outcome"]["proof"] = proof
            want = expected(data, verified="unknown")
        else:
            data["channel"]["events"][-1]["claims"]["aisle"] = proof
            want = expected(data, channel="held")
        yield f"{stage}-reuses-{source}", data, want

    # Only the initial custody slot accepts the archive as the handoff attachment.
    for name, proof in (
        ("new", c._id(["monitor", 312])),
        ("after_outcome", c._id(["monitor", 314])),
        ("stale_authority", c._id(["monitor", 312])),
        ("read", SAMPLE["read"]["remote"]["raw"]),
        ("custody", c._id(SAMPLE["custody"])),
        ("conclusion", c._id(SAMPLE["read"])),
    ):
        data = deepcopy(SAMPLE)
        watch = deepcopy(data["action"]["first"])
        when = 314 if name == "after_outcome" else 312
        if name == "after_outcome":
            data["outcome"]["sampled_ns"] = "313000000"
        watch["at_ns"] = str(when * 1000000)
        for entry in watch["coverage"].values():
            entry["through_ns"] = watch["at_ns"]
        if name != "stale_authority":
            watch["coverage"]["authority"]["proof"] = c._id(["authority", when])
        watch["coverage"]["custody"]["proof"] = proof
        data["action"]["watch"].append(watch)
        inner = use_answer()
        inner["watch"].append(use_answer(next_ns=str((when + 10) * 1000000))["first"])
        yield (
            f"watch-{name}",
            data,
            expected(data, verified="pass" if name == "new" else "unknown", action=inner),
        )


def cases():
    for vectors in (
        snapshots,
        read_cases,
        custody_cases,
        action_cases,
        outcome_cases,
        proof_cases,
        channel_cases,
    ):
        yield from vectors()


def invalid_lines():
    raw = c.dump(SAMPLE)
    yield raw.replace('"read":', '"read":null,"read":', 1)
    yield c.dump(dict(SAMPLE, grant="allow"))
    yield c.dump({key: value for key, value in SAMPLE.items() if key != "outcome"})
    yield c.dump(dict(SAMPLE, request=None))
    for part, extra in (
        ("request", dict(predicate="move")),
        ("request", dict(keeper=SAMPLE["request"]["consumer"])),
        ("request", dict(route=SAMPLE["request"]["read_pin"])),
        ("request", dict(accepted_ns="270000001")),
        ("request", dict(ttl_ns="0")),
        ("request", dict(decision_ns="269999999")),
        ("read", dict(used_ns=271000000)),
        ("read", dict(ready_ns="0249000000")),
        ("read", dict(used_ns=str(2**63))),
        ("read", dict(commit=True)),
        ("custody", dict(release=True)),
        ("action", dict(inherit_authority=True)),
        ("channel", dict(discharge=True)),
        ("outcome", dict(exited=True)),
    ):
        yield c.dump(dict(SAMPLE, **{part: {**SAMPLE[part], **extra}}))
    legacy = deepcopy(SAMPLE)
    legacy["action"]["intent"]["use"] = "1"
    del legacy["action"]["intent"]["guards"], legacy["action"]["first"]["coverage"]
    relink = c._id(legacy["action"]["intent"])
    legacy["action"]["first"]["current"] = legacy["action"]["actual"]["intent"] = relink
    legacy["outcome"]["intent"] = relink
    yield c.dump(legacy)


class AssistanceTests(unittest.TestCase):
    def test_read_budget_and_transfer_have_separate_deadlines(self):
        q, r = SAMPLE["request"], SAMPLE["read"]
        self.assertEqual(
            SAMPLE.keys(), {"request", "read", "custody", "action", "outcome", "channel"}
        )
        self.assertTrue(read_ok(q, r))
        self.assertTrue(custody_ok(SAMPLE))
        self.assertLess(int(q["until_ns"]), int(q["decision_ns"]))
        self.assertEqual(int(r["check_ns"]) + int(r["bound_ns"]), 272000000)
        self.assertEqual(int(q["until_ns"]), 273000000)
        for name, data, want in cases():
            with self.subTest(name=name):
                self.assertEqual(read_ok(data["request"], data["read"]), want["read"] == "pass")
                self.assertEqual(custody_ok(data), want["custody"] == "pass")

    def test_real_use_is_separately_bound_and_supervised(self):
        q, r, a = SAMPLE["request"], SAMPLE["read"], SAMPLE["action"]
        i, b, w = a["intent"], a["first"], a["actual"]
        for obj, kind in ((a, "input"), (i, "intent"), (b, "check"), (w, "actual")):
            self.assertEqual(obj.keys(), USE[kind].keys())
        self.assertEqual(i["use"], "2")
        for field in ("run", "clock", "clock_epoch"):
            self.assertEqual(i[field], q[field])
        self.assertEqual((i["member"], i["task"]), (q["consumer"], q["order"]))
        self.assertNotEqual(i["pin"], q["read_pin"])
        self.assertGreaterEqual(int(i["accepted_ns"]), int(q["decision_ns"]))
        self.assertEqual(i["guards"]["custody"]["contract"], c._id(r))
        self.assertEqual(i["guards"]["custody"]["since_ns"], r["used_ns"])
        self.assertEqual(i["guards"]["custody"]["source"], q["keeper"])
        self.assertEqual(b["coverage"]["custody"]["proof"], c._id(SAMPLE["custody"]))
        self.assertEqual((b["current"], w["intent"]), (c._id(i), c._id(i)))
        self.assertEqual(b["coverage"].keys(), i["guards"].keys())
        upper = int(b["at_ns"]) + int(b["bound_ns"])
        for key, proof in b["coverage"].items():
            self.assertEqual(proof["seal"], c._id({"guard": key, "intent": c._id(i)}))
            self.assertEqual(proof["from_ns"], i["guards"][key]["since_ns"])
            self.assertEqual(proof["through_ns"], b["at_ns"])
            self.assertEqual((proof["basis"], proof["intact"]), ("monitor", "pass"))
            self.assertLess(upper, int(proof["protected_until_ns"]))
        self.assertTrue(int(b["at_ns"]) <= int(w["at_ns"]) <= upper)
        self.assertIs(w["written"], True)
        self.assertEqual(w["intact"], "pass")
        self.assertEqual(a["watch"], [])
        self.assertEqual(
            use_answer()["first"]["next_ns"], str(int(b["at_ns"]) + int(i["watch_ns"]))
        )

    def test_local_evidence_and_outcome_are_fresh(self):
        a, o, r = SAMPLE["action"], SAMPLE["outcome"], SAMPLE["read"]
        i = a["intent"]
        local = a["first"]["facts"]["station"]
        self.assertEqual(local["mapping"], i["requirements"]["station"]["mapping"])
        self.assertLessEqual(int(i["accepted_ns"]), int(local["lower_ns"]))
        self.assertLessEqual(int(local["arrived_ns"]), int(a["first"]["at_ns"]))
        self.assertEqual((o["request"], o["intent"]), (c._id(SAMPLE["request"]), c._id(i)))
        self.assertGreaterEqual(
            int(o["sampled_ns"]), int(a["actual"]["at_ns"]) + int(i["tick_ns"])
        )
        self.assertEqual(o["state"], "pass")
        proofs = [
            r["remote"]["raw"],
            r["local"]["raw"],
            r["proof"],
            local["evidence"],
            *(s["proof"] for s in SAMPLE["custody"]["segments"]),
            a["actual"]["proof"],
            o["proof"],
        ]
        self.assertEqual(len(proofs), len(set(proofs)))

    def test_channel_release_uses_original_selection_and_separate_proofs(self):
        channel, q = SAMPLE["channel"], SAMPLE["request"]
        scope = c._id(channel["scope"])
        for key in ("world", "run", "clock", "clock_epoch"):
            self.assertEqual(channel["scope"][key], q[key])
        events = channel["events"]
        self.assertEqual([e["op"] for e in events], ["join", "bind", "retire", "release"])
        for event in events:
            self.assertEqual(event["scope"], scope)
            self.assertEqual(
                event.keys(),
                MEMBERSHIP["event"].keys() | MEMBERSHIP["operations"][event["op"]].keys(),
            )
        join, binding, retire, release = events
        selected = binding["selection"]
        self.assertEqual(selected["scope"], scope)
        self.assertEqual(selected["job"], q["id"])
        self.assertEqual(c._id(selected), q["route"])
        self.assertEqual(
            selected["members"][q["observer"]],
            {k: join[k] for k in ("incarnation", "manifest")},
        )
        self.assertIn(q["channel"], selected["claims"])
        for event in (retire, release):
            self.assertEqual((event["job"], event["pin"]), (q["id"], q["route"]))
        self.assertEqual(release["members"].keys(), selected["members"].keys())
        self.assertEqual(release["claims"].keys(), set(selected["claims"]))
        proofs = [
            *release["members"].values(),
            *release["claims"].values(),
            SAMPLE["read"]["proof"],
        ]
        self.assertEqual(len(set(proofs)), len(proofs))
        self.assertEqual(release["clear"], "pass")
        self.assertTrue(
            int(retire["at_ns"])
            < int(release["sampled_ns"])
            <= int(release["at_ns"])
            < int(release["until_ns"])
        )

    def test_outcome_and_clearance_require_their_own_proofs(self):
        for name, data, want in proof_cases():
            with self.subTest(name=name):
                records = [data[k] for k in ("request", "read", "custody", "action")]
                reserved = set(archive_digests(records))
                if not data["action"]["watch"]:
                    self.assertEqual(
                        data["outcome"]["proof"] in reserved, want["outcome"] != "pass"
                    )
                reserved.update(archive_digests(data["outcome"]))
                release = data["channel"]["events"][-1]
                proofs = {*release["members"].values(), *release["claims"].values()}
                self.assertEqual(proofs.isdisjoint(reserved), want["channel"] == "released")

    def test_example_and_links(self):
        root = c.ROOT / "examples/cooperation"
        guide = (root / "assistance.md").read_text(encoding="utf-8")
        links = set(re.findall(r"\]\(([^)#]+)", guide))
        self.assertIn("assistance-example.json", links)
        for link in links:
            if not link.startswith("https://"):
                self.assertTrue((root / link).is_file(), link)
