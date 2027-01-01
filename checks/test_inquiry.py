"""Independent batch, occupancy and fairness checks for multi-resource inquiries."""

import re
import unittest
from collections import Counter
from copy import deepcopy
from itertools import combinations, groupby, product

from . import conformance as c

SAMPLE = c.read("examples/cooperation/inquiry-example.json")
STATION = c.read("examples/cooperation/inquiry-station.json")
OTHER = "0" * 64
UNKNOWN = ("unknown", "unknown")
SEEN = ("pass", "unknown")
UNIQUE = ("pass", "pass")
FAIL = ("fail", "unknown")
DENIED = ("pass", "fail")


def stamp(plan, slot, **subject):
    return c._id(dict(plan=c._id(plan), slot=slot, **subject))


def batch(
    jobs=("AB", "AB"), *, policy="common", reverse=False, number=1, acks=("AB",), held=None
):
    """One-character names keep small counterexamples legible. Each job has its own member."""
    questions = {}
    ports = {k: c._id(["port", k]) for k in sorted(set("".join(jobs)))}
    for i, owners in enumerate(jobs):
        key = f"Q{i}"
        questions[key] = dict(
            member=chr(ord("A") + i),
            order=f"job.{i}",
            station=f"station.{i}",
            target=f"tray.{i}",
            occupancy=c._id(["occupancy", i]),
            keeper="fixture",
            verifier="inspector",
            accepted_ns="1",
            ready_by_ns="12",
            until_ns="16",
            ttl_ns="13",
            needs={k: dict(source=f"eye.{k}", roles=[f"role.{k}"]) for k in owners},
        )
    plan = dict(
        world="simulation",
        run="cell",
        clock="plant",
        clock_epoch=1,
        batch=number,
        policy=policy,
        priority=sorted(questions, reverse=reverse),
        ports=ports,
        questions=questions,
        held=held or {},
    )
    slots = [
        dict(
            acks={k: stamp(plan, s, owner=k) for k in owners if k in ports},
            answers={},
            returns={},
        )
        for s, owners in enumerate(acks, 1)
    ]
    return dict(plan=plan, slots=slots)


def answer(data, key="Q0", slot=1):
    plan = data["plan"]
    q = plan["questions"][key]
    ticket = stamp(plan, slot, question=key)
    parts = {
        k: dict(
            ticket=ticket,
            source=need["source"],
            raw=c._id([ticket, "raw", k]),
            support=list(need["roles"]),
            state="pass",
            lower_ns=str(3 + i),
            upper_ns="7",
            arrived_ns="10",
        )
        for i, (k, need) in enumerate(q["needs"].items())
    }
    custody = [
        dict(
            ticket=ticket,
            occupancy=q["occupancy"],
            source=q["keeper"],
            from_ns=a,
            through_ns=b,
            state="pass",
            proof=c._id([ticket, a, b]),
        )
        for a, b in (("3", "9"), ("9", "14"))
    ]
    unique = dict(
        ticket=ticket,
        source=q["verifier"],
        occupancy=q["occupancy"],
        at_ns="14",
        state="pass",
        proof=c._id([ticket, "exclusive"]),
    )
    result = dict(
        ticket=ticket,
        parts=parts,
        ready_ns="12",
        check_ns="13",
        bound_ns="2",
        checked_ns="14",
        custody=custody,
        unique=unique,
    )
    data["slots"][slot - 1]["answers"][key] = result
    return result


def release(data, owner, key="Q0", slot=1):
    plan = data["plan"]
    identity = (
        plan["held"][owner]
        if key is None
        else dict(ticket=stamp(plan, slot, question=key), pin=plan["ports"][owner])
    )
    claim = dict(identity, state="pass", proof=c._id([identity, owner, slot]))
    data["slots"][slot - 1]["returns"][owner] = claim
    return claim


def expected(data, observations=None, released=()):
    """Count complete ballots. Observation grades and releases are labelled separately."""
    plan = data["plan"]
    jobs = plan["questions"]
    rank = plan["priority"]
    pending = set(jobs)
    held = plan["held"].copy()
    slots = []
    questions = {q: dict(slot=None, seen="unknown", unique="unknown") for q in jobs}
    for number, inputs in enumerate(data["slots"], 1):
        votes = {}
        occupied = {claim["pin"] for claim in held.values()}
        for owner, value in inputs["acks"].items():
            if owner in held or plan["ports"][owner] in occupied:
                continue
            if value != stamp(plan, number, owner=owner):
                continue
            possible = [q for q in rank if q in pending and owner in jobs[q]["needs"]]
            local = [q for q in possible if jobs[q]["member"] == owner]
            if possible:
                votes[owner] = local[0] if local and plan["policy"] == "local" else possible[0]
        tally = Counter(votes.values())
        started = {
            q: stamp(plan, number, question=q)
            for q, n in tally.items()
            if n == len(jobs[q]["needs"])
        }
        pending.difference_update(started)
        for q, ticket in started.items():
            seen, unique = (observations or {}).get(q, UNKNOWN)
            questions[q] = dict(slot=number, seen=seen, unique=unique)
            for owner in jobs[q]["needs"]:
                held[owner] = dict(ticket=ticket, pin=plan["ports"][owner])
        partial = sorted(k for k, q in votes.items() if q in pending)
        freed = sorted(released[number - 1]) if number <= len(released) else []
        for k in freed:
            del held[k]
        slots.append(
            dict(
                votes=votes, partial=partial, started=started, released=freed, held=held.copy()
            )
        )
    waits = [v["slot"] - 1 for v in questions.values() if v["slot"] is not None]
    misses = dict.fromkeys((q["member"] for q in jobs.values()), 0)
    for q in pending:
        misses[jobs[q]["member"]] += 1
    metrics = dict(
        requests=len(jobs),
        started=len(waits),
        seen=sum(v["seen"] == "pass" for v in questions.values()),
        unique=sum(v["unique"] == "pass" for v in questions.values()),
        partial=sum(len(v["partial"]) for v in slots),
        max_wait=max(waits, default=None),
        misses=misses,
    )
    return dict(error=None, plan=c._id(plan), slots=slots, questions=questions, metrics=metrics)


def ballots():
    # Exhaust both rankings and policies on all nonempty subsets of two owners.
    needs = ("A", "B", "AB")
    for jobs, policy, reverse in product(
        product(needs, repeat=2), ("common", "local"), (False, True)
    ):
        data = batch(jobs, policy=policy, reverse=reverse, acks=("AB", "AB"))
        yield f"ballot-{jobs}-{policy}-{reverse}", data, expected(data)
    # A vote on one slot cannot complete another. A stale acknowledgement has the same effect as silence.
    for acks in product(("", "A", "B", "AB"), repeat=2):
        data = batch(("AB",), acks=acks)
        yield f"availability-{acks}", data, expected(data)
    data = batch(("AB",), acks=("A", "AB"))
    data["slots"][1]["acks"]["A"] = data["slots"][0]["acks"]["A"]
    yield "stale-slot", data, expected(data)
    data = batch()
    data["plan"]["batch"] += 1
    yield "stale-plan", data, expected(data)


def holds():
    for field, value in (
        ("ticket", OTHER),
        ("pin", OTHER),
        ("proof", None),
        ("state", "fail"),
        ("state", "unknown"),
        ("proof", "duplicate"),
        ("proof", "raw"),
    ):
        data = batch(acks=("AB", "AB"))
        r = answer(data)
        a, b = release(data, "A"), release(data, "B")
        a[field] = {"duplicate": b["proof"], "raw": r["parts"]["A"]["raw"]}.get(value, value)
        freed = "" if value == "duplicate" else "B"
        yield f"exit-{field}-{value}", data, expected(data, {"Q0": UNIQUE}, (freed,))
    data = batch(acks=("AB", "AB"))
    release(data, "A")
    release(data, "B")
    yield "all-return", data, expected(data, released=("AB",))
    old = dict(pin=c._id("prior-incarnation"), ticket=c._id("prior-ticket"))
    for pin in (old["pin"], c._id(["port", "A"])):
        data = batch(("AB",), held={"A": old}, acks=("AB", "AB"))
        release(data, "A", key=None)["pin"] = pin
        yield (
            f"return-prior-{pin}",
            data,
            expected(data, released=("A" if pin == old["pin"] else "",)),
        )
    data = batch((), held={"retired": old})
    release(data, "retired", key=None)
    yield "drain-only", data, expected(data, released=(["retired"],))
    # One pin changes names. The independent port still votes in the first slot.
    for renamed in (False, True):
        prior = dict(old, pin=c._id(["port", "B"]))
        data = batch(("B", "A"), held={"retired": prior}, acks=("AB", "AB"))
        release(data, "retired", key=None)
        returns = data["slots"][0]["returns"]
        if renamed:
            returns["B"] = returns.pop("retired")
        freed = [] if renamed else ["retired"]
        yield f"release-as-new-{renamed}", data, expected(data, released=(freed,))
    for stale in (False, True):
        data = batch(acks=("AB", "AB"))
        a = release(data, "A")
        release(data, "B")
        if stale:
            a["pin"] = OTHER
            data["slots"][1]["returns"]["A"] = dict(a, pin=data["plan"]["ports"]["A"])
        else:
            release(data, "A", key="Q1", slot=2)["proof"] = a["proof"]
        yield f"reused-proof-{stale}", data, expected(data, released=("B" if stale else "AB",))


def observations():
    """Change one claim at a time. Grades are independent of the Rust implementation."""
    for path, value, grades in (
        ("ticket", OTHER, FAIL),
        ("parts.A.ticket", OTHER, FAIL),
        ("parts.A.source", "eye.B", FAIL),
        ("parts.A.support", [], UNKNOWN),
        ("parts.A.support", ["extra", "role.A"], UNIQUE),
        ("parts.A.state", "unknown", UNKNOWN),
        ("parts.A.lower_ns", "0", UNKNOWN),
        ("parts.B.lower_ns", "2", UNKNOWN),  # earlier of the two clocks determines freshness
        ("parts.B.upper_ns", "11", UNKNOWN),
        ("parts.B.arrived_ns", "13", UNKNOWN),
        ("ready_ns", "13", UNKNOWN),
        ("check_ns", "11", UNKNOWN),
        ("bound_ns", None, UNKNOWN),
        ("bound_ns", "3", UNKNOWN),  # U equals the first invalid instant
        ("checked_ns", "16", UNKNOWN),
        ("custody", [], UNKNOWN),
        ("custody.0.from_ns", "4", UNKNOWN),
        ("custody.1.from_ns", "8", UNIQUE),
        ("custody.1.from_ns", "10", UNKNOWN),
        ("custody.1.through_ns", "15", UNKNOWN),
        ("custody.1.proof", None, UNKNOWN),
        ("custody.0.occupancy", OTHER, FAIL),
        ("custody.0.ticket", OTHER, FAIL),
        ("custody.0.source", "other", FAIL),
        ("custody.0.state", "fail", FAIL),
        ("unique", None, SEEN),
        ("unique.at_ns", "13", SEEN),
        ("unique.proof", None, SEEN),
        ("unique.state", "unknown", SEEN),
        ("unique.state", "fail", DENIED),
        ("unique.source", "fixture", DENIED),
        ("unique.occupancy", OTHER, DENIED),
        ("unique.ticket", OTHER, DENIED),
    ):
        data = batch()
        c._patch(answer(data), {path: value})
        yield f"{path}={value}", data, expected(data, {"Q0": grades})
    for state in ("pass", "fail"):
        data = batch()
        r = answer(data)
        del r["parts"]["A"]
        r["parts"]["B"].update(support=["role.A", "role.B"], state=state)
        grades = UNKNOWN if state == "pass" else FAIL
        yield f"missing-with-{state}", data, expected(data, {"Q0": grades})
    for state in ("fail", "unknown"):
        data = batch()
        r = answer(data)
        r["parts"]["B"]["state"] = state
        r["unique"]["state"] = "fail"
        yield f"independent-veto-{state}", data, expected(data, {"Q0": (state, "fail")})


def evidence():
    # Another claim or a rejected binding is not a fresh exit record.
    for tag in ("release", "held", "parts", "custody", "stale-ticket", "stale-pin"):
        data = batch()
        r = answer(data)
        a, b = release(data, "A"), release(data, "B")
        if tag == "stale-ticket":
            r["parts"]["A"]["ticket"] = b["proof"]
        elif tag == "stale-pin":
            a["pin"] = b["proof"]
        else:
            archive = {"release": a, "held": dict(ticket=a["ticket"], pin=a["pin"])}
            b["proof"] = c._id(archive[tag] if tag in archive else r[tag])
        freed = "" if tag == "stale-pin" else "A"
        grade = FAIL if tag == "stale-ticket" else UNIQUE
        yield f"exit-as-{tag}", data, expected(data, {"Q0": grade}, (freed,))

    for role in ("part", "segment", "verifier", "owner"):
        data = batch()
        r = answer(data)
        raw = r["parts"]["A"]["raw"]
        if role == "part":
            r["parts"]["B"]["raw"] = raw
        elif role == "segment":
            r["custody"][1]["proof"] = r["custody"][0]["proof"]
        elif role == "verifier":
            r["unique"]["proof"] = r["custody"][1]["proof"]
        else:
            r["custody"][0]["proof"] = data["plan"]["ports"]["B"]
        yield (
            f"duplicate-{role}",
            data,
            expected(data, {"Q0": DENIED if role == "verifier" else FAIL}),
        )

    for same_slot, kind in product((False, True), ("raw", "monitor", "verifier")):
        data = batch(("A", "B"), acks=("AB",) if same_slot else ("A", "B"))
        first = answer(data)
        last = answer(data, "Q1", slot=len(data["slots"]))
        if kind == "raw":
            last["parts"]["B"]["raw"] = first["parts"]["A"]["raw"]
        elif kind == "monitor":
            last["custody"][0]["proof"] = first["custody"][0]["proof"]
        else:
            last["unique"]["proof"] = first["unique"]["proof"]
        conflict = DENIED if kind == "verifier" else FAIL
        grades = {"Q0": conflict if same_slot else UNIQUE, "Q1": conflict}
        yield f"two-launches-{kind}-{same_slot}", data, expected(data, grades)


def cases():
    yield "example", SAMPLE, expected(SAMPLE, {"Q0": SEEN, "Q2": UNIQUE}, ("AC", "C"))
    data = batch(("AB", "A", "B"))
    yield "greedy", data, expected(data)
    for family in (ballots, holds, observations, evidence):
        yield from family()


def series_result(steps):
    """Derive participation and streaks from individual labelled results, including absent batches."""
    members = {q["member"] for data, _ in steps for q in data["plan"]["questions"].values()}
    report = {}
    for who in members:
        batches = [
            [
                out["questions"][k]
                for k, q in d["plan"]["questions"].items()
                if q["member"] == who
            ]
            for d, out in steps
        ]
        all_jobs = [job for group in batches for job in group]
        waits = [job["slot"] - 1 for job in all_jobs if job["slot"] is not None]
        skipped = [
            bool(group) and all(job["slot"] is None for job in group) for group in batches
        ]
        runs = (len(list(group)) for skip, group in groupby(skipped) if skip)
        unserved = [
            len(d["slots"])
            for (d, _), group in zip(steps, batches, strict=True)
            if any(job["slot"] is None for job in group)
        ]
        partial = sum(
            d["plan"]["questions"][slot["votes"][owner]]["member"] == who
            for d, out in steps
            for slot in out["slots"]
            for owner in slot["partial"]
        )
        report[who] = dict(
            requests=len(all_jobs),
            started=len(waits),
            seen=sum(job["seen"] == "pass" for job in all_jobs),
            unique=sum(job["unique"] == "pass" for job in all_jobs),
            missed=len(all_jobs) - len(waits),
            max_wait=max(waits, default=None),
            max_miss_run=max(runs, default=0),
            max_unserved_slots=max(unserved, default=None),
            partial=partial,
        )
    return dict(
        error=None, batches=len(steps), held=steps[-1][1]["slots"][-1]["held"], members=report
    )


def series_cases():
    for mode in ("fixed", "rotate", "absent", "renamed", "one-member"):
        steps = []
        for n in range(1, 5):
            if n == 2 and mode == "absent":
                data = batch((), number=n)
                steps.append((data, expected(data)))
                continue
            data = batch(number=n, reverse=mode == "rotate" and n % 2 == 0)
            plan = data["plan"]
            if mode == "renamed":
                plan["priority"][1] = f"ask.{n}"
                plan["questions"][f"ask.{n}"] = plan["questions"].pop("Q1")
            if mode == "one-member":
                plan["questions"]["Q1"]["member"] = "A"
            data["slots"][0]["acks"] = {k: stamp(plan, 1, owner=k) for k in plan["ports"]}
            winner = plan["priority"][0]
            answer(data, winner)
            for k in plan["ports"]:
                release(data, k, winner)
            steps.append((data, expected(data, {winner: UNIQUE}, ("AB",))))
        yield mode, [d for d, _ in steps], series_result(steps)

    # A misses three then two slots. In the second batch A's partial vote
    # belongs to requester B, which eventually starts in that batch.
    first = batch(("AB",), acks=("A", "A", "A"))
    second = batch(number=2, acks=("A", "AB"), reverse=True)
    steps = [(d, expected(d)) for d in (first, second)]
    yield "unequal", [first, second], series_result(steps)

    first = batch()
    label = expected(first)
    second = batch(number=2, held=label["slots"][-1]["held"], acks=("AB", "AB"))
    for k in ("A", "B"):
        release(second, k, key=None)
    steps = [(first, label), (second, expected(second, released=("AB",)))]
    yield "late-release", [first, second], series_result(steps)

    first = batch(("A",))
    label = expected(first)
    second = batch(("B",), number=2, held=label["slots"][-1]["held"], acks=("B", "B"))
    plan = second["plan"]
    plan["ports"]["B"] = plan["held"]["A"]["pin"]
    for s, slot in enumerate(second["slots"], 1):
        slot["acks"]["B"] = stamp(plan, s, owner="B")
    release(second, "A", key=None)
    steps = [(first, label), (second, expected(second, released=("A",)))]
    yield "renamed-port", [first, second], series_result(steps)

    first, second = batch(), batch(number=2)
    previous = answer(first)
    for k in ("A", "B"):
        release(first, k)
    latter = answer(second)
    latter["parts"]["A"]["raw"] = previous["parts"]["A"]["raw"]
    release(second, "A")["proof"] = first["slots"][0]["returns"]["A"]["proof"]
    release(second, "B")
    steps = [
        (first, expected(first, {"Q0": UNIQUE}, ("AB",))),
        (second, expected(second, {"Q0": FAIL}, ("B",))),
    ]
    yield "replayed", [first, second], series_result(steps)


def station_case(
    name, history, state, *, key="Q2", data=SAMPLE, grade=UNIQUE, returned=("AC", "C")
):
    """Hand-label the Membership result separately from the read and sender ledger."""
    row = dict(inquiry=data, question=key, history=history)
    report = expected(data, {"Q0": SEEN, "Q2": grade}, returned)
    outstanding = None
    if state == "held":
        outstanding = history["events"][1]["selection"]["claims"]
    elif state == "released":
        outstanding = []
    return (
        name,
        row,
        dict(
            error=None,
            question=key,
            answer=report["questions"][key],
            held=report["slots"][-1]["held"],
            station=state,
            outstanding=outstanding,
        ),
    )


def no_answer(changes):
    plan = deepcopy(SAMPLE["plan"])
    plan["questions"] = {"Q2": plan["questions"]["Q2"]}
    plan["priority"] = ["Q2"]
    c._patch(plan, changes)
    acks = {k: stamp(plan, 1, owner=k) for k in "BC"}
    return dict(plan=plan, slots=[dict(acks=acks, answers={}, returns={})])


def station_cases():
    yield station_case("no-history", None, "unknown")
    yield station_case("other-question", STATION, "unknown", key="Q0")
    yield station_case("not-started", STATION, "unknown", key="Q1")
    for n, state in enumerate(("unknown", "held", "held", "released"), 1):
        yield station_case(f"station-{n}", dict(STATION, events=STATION["events"][:n]), state)
    q = SAMPLE["plan"]["questions"]["Q2"]
    at = int(q["accepted_ns"])
    r = SAMPLE["slots"][1]["answers"]["Q2"]
    checked = int(r["checked_ns"])
    for path, value, state in (
        ("0.member", "other", "unknown"),
        ("1.scope", OTHER, "unknown"),
        ("1.at_ns", str(at), "released"),
        ("1.at_ns", str(at + 1), "unknown"),
        ("2.pin", OTHER, "held"),
        ("3.pin", OTHER, "held"),
        ("3.claims", {}, "held"),
        ("3.members", {}, "held"),
        ("3.clear", "unknown", "held"),
        ("3.until_ns", STATION["events"][3]["at_ns"], "held"),
    ):
        h = deepcopy(STATION)
        c._patch(h, {"events." + path: value})
        yield station_case(f"history-{path}-{value}", h, state)

    # Change one frozen condition, then request a fresh ballot with no response.
    for field, value in (
        ("world", "physical"),
        ("run", "other"),
        ("clock", "other"),
        ("clock_epoch", 6),
        ("questions.Q2.keeper", "other"),
        ("questions.Q2.order", "other"),
        ("questions.Q2.station", "other"),
        ("questions.Q2.target", "other"),
        ("questions.Q2.occupancy", OTHER),
    ):
        yield station_case(
            field,
            STATION,
            "unknown",
            data=no_answer({field: value}),
            grade=UNKNOWN,
            returned=(),
        )

    for change, state in (
        ("no-reply", "released"),
        ("missing-keeper", "unknown"),
        ("extra-claim", "held"),
    ):
        h = deepcopy(STATION)
        join, bind, retire, end = h["events"]
        s = bind["selection"]
        if change == "missing-keeper":
            join["member"] = "spare"
            for obj in (s, end):
                obj["members"]["spare"] = obj["members"].pop(q["keeper"])
        if change == "extra-claim":
            s["claims"].insert(0, "aisle")
        end["pin"] = retire["pin"] = c._id(s)
        data = no_answer({"questions.Q2.occupancy": end["pin"]})
        yield station_case(change, h, state, data=data, grade=UNKNOWN, returned=())

    # Even an unsuccessful response advances the cutoff. With no response, only
    # acceptance is known. The Membership exit itself is valid on both sides.
    for kind, delta in product(("absent", "early", "failed", "passed"), (-1, 0, 1)):
        data = deepcopy(SAMPLE)
        answers = data["slots"][1]["answers"]
        if kind == "absent":
            answers.clear()
        elif kind == "early":
            answers["Q2"]["checked_ns"] = str(at - 10)
        elif kind == "failed":
            answers["Q2"]["parts"]["B"]["state"] = "fail"
        cutoff = at if kind in ("absent", "early") else checked
        h = deepcopy(STATION)
        h["events"][2]["at_ns"] = str(cutoff - 2)
        h["events"][3]["sampled_ns"] = str(cutoff + delta)
        grade = {"absent": UNKNOWN, "early": UNKNOWN, "failed": FAIL, "passed": UNIQUE}[kind]
        yield station_case(
            f"after-{kind}-{delta}",
            h,
            "released" if delta > 0 else "held",
            data=data,
            grade=grade,
        )

    join, bind, _, end = STATION["events"]
    last = SAMPLE["slots"][1]
    for source, proof in {
        "scope": join["scope"],
        "manifest": join["manifest"],
        "plan": bind["selection"]["plan"],
        "join": c._id(join),
        "instance": c._id(bind["selection"]["members"][q["keeper"]]),
        "occupancy": q["occupancy"],
        "member": end["members"][q["keeper"]],
        "target": end["claims"][q["target"]],
        "ticket": r["ticket"],
        "answer": c._id(r),
        "frame": r["parts"]["C"]["raw"],
        "custody": r["custody"][1]["proof"],
        "unique": r["unique"]["proof"],
        "port": SAMPLE["plan"]["ports"]["B"],
        "sender": SAMPLE["slots"][0]["returns"]["A"]["proof"],
        "batch": c._id(SAMPLE),
        "slots": c._id(SAMPLE["slots"]),
        "slot": c._id(last),
        **{name: c._id(value) for name, value in last.items()},
    }.items():
        h = deepcopy(STATION)
        h["events"][-1]["claims"][q["station"]] = proof
        yield station_case(f"station-reuses-{source}", h, "held")

    previous = deepcopy(end)
    for field in ("claims", "members"):
        previous[field] = {k: c._id(["previous", k]) for k in end[field]}
    for fresh in (False, True):
        h = deepcopy(STATION)
        h["events"].insert(-1, dict(previous if fresh else end, clear="fail"))
        yield station_case(f"retry-{fresh}", h, "released" if fresh else "held")
    h = deepcopy(STATION)
    h["events"].append(dict(end, clear="fail"))
    yield station_case("late-duplicate", h, "released")
    h = deepcopy(STATION)
    h["events"].insert(-1, dict(previous, sampled_ns=str(checked)))
    h["events"][2]["at_ns"] = str(checked - 1)
    yield station_case("membership-already-exited", h, "held")


def invalid_station():
    row = dict(inquiry=SAMPLE, question="Q2", history=STATION)
    yield c.dump(row).replace('"history":', '"history":null,"history":', 1)
    for field, value in (
        ("question", "Q9"),
        ("history", "$delete"),
        ("write", True),
        ("inquiry.slots", []),
        ("history.events", []),
        ("history.events.0.incarnation", True),
        ("history.events.3.clear", "ok"),
        ("history.events.1.selection.claims", ["tray.C", "door.C"]),
    ):
        data = deepcopy(row)
        c._patch(data, {field: value})
        yield c.dump(data)


def invalid_lines():
    raw = c.dump(batch())
    yield raw.replace('"batch":', '"batch":1,"batch":', 1)
    for path, value in (
        ("grant", True),
        ("slots", []),
        ("slots.0.returns", "$delete"),
        ("plan.priority", ["Q1"]),
        ("plan.priority", ["Q1", "Q1"]),
        ("plan.policy", "fastest"),
        ("plan.batch", True),
        ("plan.batch", 0),
        ("plan.batch", 1.0),
        ("plan.ports.B", batch()["plan"]["ports"]["A"]),
        ("plan.questions.Q0.accepted_ns", "01"),
        ("plan.questions.Q0.ready_by_ns", "16"),
        ("plan.questions.Q0.until_ns", 16),
        ("plan.questions.Q0.ttl_ns", "0"),
        ("plan.questions.Q0.needs", {}),
        ("plan.questions.Q0.needs.A.source", "eye.B"),
        ("plan.questions.Q0.needs.A.roles", []),
        ("plan.questions.Q0.verifier", "fixture"),
        ("slots.0.acks.Z", OTHER),
        ("slots.0.acks.A", "A" * 64),
    ):
        data = batch()
        c._patch(data, {path: value})
        yield c.dump(data)
    for path, value in (
        ("parts.A.support", ["z", "a"]),
        ("parts.A.support", ["a", "a"]),
        ("parts.A.source", "fixture alias"),
        ("bound_ns", str(2**63)),
        ("unique.authority", "pass"),
        ("custody.0.state", False),
    ):
        data = batch()
        c._patch(answer(data), {path: value})
        yield c.dump(data)
    data = batch(("A", "B"))
    r = answer(data)
    r["parts"]["B"] = r["parts"]["A"]
    yield c.dump(data)
    data = batch(acks=("AB", "AB"))
    answer(data, slot=2)
    yield c.dump(data)
    data = batch()
    answer(data, "Q1")
    yield c.dump(data)


def invalid_series():
    yield "[]"
    first = batch()
    yield c.dump([first, batch(number=2)])  # previous holds silently dropped
    prior = expected(first)["slots"][-1]["held"]
    for field, value in (
        ("batch", 1),
        ("batch", 3),
        ("world", "physical"),
        ("clock", "other"),
        ("run", "other"),
        ("clock_epoch", 2),
        ("held.A.pin", OTHER),
        ("held.B.ticket", OTHER),
    ):
        second = batch(number=2, held={k: v.copy() for k, v in prior.items()})
        c._patch(second["plan"], {field: value})
        yield c.dump([first, second])


class InquiryTests(unittest.TestCase):
    def test_station_exit_is_bound_to_the_original_question(self):
        p = SAMPLE["plan"]
        q = p["questions"]["Q2"]
        scope = STATION["scope"]
        self.assertEqual(scope["owner"], q["keeper"])
        for k in ("world", "run", "clock", "clock_epoch"):
            self.assertEqual(scope[k], p[k])
        events = STATION["events"]
        self.assertEqual([e["op"] for e in events], ["join", "bind", "retire", "release"])
        join, bind, retire, end = events
        s = bind["selection"]
        for e in [*events, s]:
            self.assertEqual(e["scope"], c._id(scope))
        self.assertEqual(c._id(s), q["occupancy"])
        self.assertEqual(s["job"], q["order"])
        self.assertEqual(join["member"], q["keeper"])
        self.assertEqual(
            s["members"][q["keeper"]], {k: join[k] for k in ("manifest", "incarnation")}
        )
        self.assertEqual(s["claims"], sorted([q["station"], q["target"]]))
        for e in (retire, end):
            self.assertEqual((e["job"], e["pin"]), (q["order"], q["occupancy"]))
        self.assertTrue(
            int(join["at_ns"])
            <= int(bind["at_ns"])
            <= int(q["accepted_ns"])
            < min(int(join["until_ns"]), int(s["until_ns"]))
        )
        answer_end = int(SAMPLE["slots"][1]["answers"]["Q2"]["checked_ns"])
        self.assertTrue(
            max(answer_end, int(retire["at_ns"]))
            < int(end["sampled_ns"])
            <= int(end["at_ns"])
            < int(end["until_ns"])
        )
        self.assertEqual(end["clear"], "pass")
        proofs = []
        for kind in ("claims", "members"):
            self.assertEqual(set(s[kind]), end[kind].keys())
            proofs.extend(end[kind].values())
        self.assertEqual(len(proofs), len(set(proofs)))
        for proof in proofs:
            self.assertNotIn(proof, c.dump(SAMPLE))
        outcomes = {name: r for name, _, r in station_cases()}
        self.assertEqual(set(outcomes["station-4"]["held"]), {"B"})
        self.assertEqual(outcomes["station-4"]["outstanding"], [])
        self.assertEqual(outcomes["extra-claim"]["outstanding"], ["aisle", "door.C", "tray.C"])
        self.assertEqual(set(outcomes["no-reply"]["held"]), {"B", "C"})
        self.assertEqual(outcomes["no-reply"]["station"], "released")

    def test_guide_references_the_archive_and_review(self):
        root = c.ROOT / "examples/cooperation"
        guide = (root / "inquiry.md").read_text(encoding="utf-8")
        links = set(re.findall(r"\]\(([^)#]+)", guide))
        self.assertLessEqual(
            {"inquiry-example.json", "inquiry-station.json", "../../checks/test_inquiry.py"}, links
        )
        for name in links:
            if "://" not in name:
                self.assertTrue((root / name).is_file(), name)

    def test_example_binds_votes_parts_and_exits_to_their_own_slot(self):
        _, data, report = next(cases())
        plan = data["plan"]
        self.assertEqual(
            report["metrics"],
            dict(
                requests=3,
                started=2,
                seen=2,
                unique=1,
                partial=2,
                max_wait=1,
                misses={"A": 0, "B": 1, "C": 0},
            ),
        )
        self.assertEqual([s["partial"] for s in report["slots"]], [["B"], ["A"]])
        self.assertEqual(list(report["slots"][-1]["held"]), ["B"])
        proofs = []
        for number, s in enumerate(data["slots"], 1):
            self.assertEqual(
                s["acks"], {k: stamp(plan, number, owner=k) for k in plan["ports"]}
            )
            (key,) = s["answers"]
            q, r = plan["questions"][key], s["answers"][key]
            ticket = stamp(plan, number, question=key)
            self.assertEqual(r["ticket"], ticket)
            self.assertEqual(r["parts"].keys(), q["needs"].keys())
            start = min(int(v["lower_ns"]) for v in r["parts"].values())
            for k, p in r["parts"].items():
                need = q["needs"][k]
                self.assertEqual(
                    (p["ticket"], p["source"], p["state"]), (ticket, need["source"], "pass")
                )
                self.assertLessEqual(set(need["roles"]), set(p["support"]))
                self.assertTrue(
                    int(q["accepted_ns"])
                    <= int(p["lower_ns"])
                    <= int(p["upper_ns"])
                    <= int(p["arrived_ns"])
                    <= int(r["ready_ns"])
                    <= int(q["ready_by_ns"])
                )
                proofs.append(p["raw"])
            upper = int(r["check_ns"]) + int(r["bound_ns"])
            self.assertTrue(
                int(r["ready_ns"])
                <= int(r["check_ns"])
                <= int(r["checked_ns"])
                <= upper
                < min(int(q["until_ns"]), start + int(q["ttl_ns"]))
            )
            for interval in r["custody"]:
                self.assertEqual(
                    (
                        interval["source"],
                        interval["ticket"],
                        interval["occupancy"],
                        interval["state"],
                    ),
                    (q["keeper"], ticket, q["occupancy"], "pass"),
                )
                self.assertEqual(int(interval["from_ns"]), start)
                start = int(interval["through_ns"])
                proofs.append(interval["proof"])
            self.assertEqual(start, int(r["checked_ns"]))
            self.assertEqual(r["unique"] is None, key == "Q0")
            if u := r["unique"]:
                self.assertEqual(
                    (u["ticket"], u["occupancy"], u["source"], u["at_ns"], u["state"]),
                    (ticket, q["occupancy"], q["verifier"], r["checked_ns"], "pass"),
                )
                proofs.append(u["proof"])
            self.assertEqual(sorted(s["returns"]), report["slots"][number - 1]["released"])
            for k, x in s["returns"].items():
                self.assertEqual(
                    (x["ticket"], x["pin"], x["state"]), (ticket, plan["ports"][k], "pass")
                )
                proofs.append(x["proof"])
        self.assertNotIn(None, proofs)
        self.assertEqual(len(proofs), len(set(proofs)))

    def test_votes_are_not_an_optimum_or_a_permanent_reservation(self):
        data = batch(("AB", "A", "B"))
        needs = [set(q["needs"]) for q in data["plan"]["questions"].values()]
        ideal = max(
            n
            for n in range(len(needs) + 1)
            for subset in combinations(needs, n)
            if sum(map(len, subset)) == len(set().union(*subset))
        )
        self.assertEqual((ideal, expected(data)["metrics"]["started"]), (2, 1))
        local = expected(batch(policy="local"))
        self.assertEqual(local["slots"][0]["partial"], ["A", "B"])
        self.assertEqual(local["slots"][0]["held"], {})
        self.assertIsNone(local["metrics"]["max_wait"])
        separate = expected(batch(("AB",), acks=("A", "B")))
        self.assertEqual(
            (separate["metrics"]["partial"], separate["metrics"]["started"]), (2, 0)
        )

    def test_equal_throughput_can_hide_persistent_misses(self):
        results = {name: r["members"] for name, _, r in series_cases()}
        for name in ("fixed", "rotate", "renamed"):
            self.assertEqual(sum(m["started"] for m in results[name].values()), 4)
        self.assertEqual(results["fixed"]["B"]["max_miss_run"], 4)
        self.assertEqual(results["renamed"]["B"]["max_miss_run"], 4)
        self.assertEqual(results["rotate"]["B"]["max_miss_run"], 1)
        self.assertEqual(results["absent"]["B"]["max_miss_run"], 2)
        self.assertEqual(results["one-member"]["A"]["missed"], 4)
        self.assertEqual(results["one-member"]["A"]["max_miss_run"], 0)
        self.assertEqual(results["late-release"]["A"]["max_wait"], 1)
        self.assertEqual(results["renamed-port"]["A"]["max_wait"], 1)
        a, b = results["unequal"]["A"], results["unequal"]["B"]
        self.assertEqual((a["max_unserved_slots"], a["partial"]), (3, 3))
        self.assertEqual((b["max_unserved_slots"], b["partial"]), (None, 1))
        self.assertEqual(results["one-member"]["A"]["max_unserved_slots"], 1)

    def test_archives_keep_unanswered_questions_and_misses(self):
        for name, data, result in cases():
            with self.subTest(name=name):
                metrics = result["metrics"]
                self.assertEqual(
                    metrics["requests"], metrics["started"] + sum(metrics["misses"].values())
                )
                self.assertLessEqual(metrics["unique"], metrics["seen"])
                self.assertLessEqual(metrics["seen"], metrics["started"])
                for slot, response in zip(data["slots"], result["slots"], strict=True):
                    self.assertLessEqual(slot["answers"].keys(), response["started"].keys())
                    self.assertLessEqual(set(response["released"]), slot["returns"].keys())
                    self.assertFalse(set(response["partial"]) & response["held"].keys())
                    for owner in response["released"]:
                        self.assertEqual(slot["returns"][owner]["state"], "pass")
