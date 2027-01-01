"""Assemble Collective 1 examples from independent Lock and Learning fixtures.

Link edited records from the leaves up. Expected decisions are in the JSON corpus.
"""

import copy
import hashlib


def label(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def sample(mode, base, vector, identify):
    def context(subject):
        return dict(
            subject=subject,
            world="simulation",
            domain=label(subject + ".domain"),
            interface=label("dock.v1"),
            structure=label("cart.v1"),
            adapter=label(subject + ".axes"),
            calibration=label(subject + ".zero"),
            members=[],
        )

    def seed(ctx, release):
        return dict(
            vector["seed"],
            subject=ctx["subject"],
            domain=ctx["domain"],
            release_id=identify(release),
        )

    def unit(ctx, slots):
        return dict(
            collective="1",
            context=identify(ctx),
            portable=slots,
            local=label(ctx["subject"] + ".fit"),
        )

    def origin(subject, slots):
        ctx = context(subject)
        package = unit(ctx, slots)
        release = copy.deepcopy(base)
        release["artifacts"]["memory"] = identify(package)
        return dict(selection=seed(ctx, release), release=release, context=ctx, unit=package)

    a, b, other = label("approach"), label("brake"), label("alternate")
    ctx = context("cart.two")
    before, after = {}, {"entry": a}
    origins = [origin("cart.one", {"entry": a})]
    method = dict(
        collective="1",
        kind="transfer",
        algorithm=label("learn"),
        sources=[],
        ancestor=None,
        resolve={},
    )
    if mode in ("group", "local"):
        method["kind"] = "local"
        origins = []
    if mode == "group":
        ctx = context("fleet")
        for role in ("giver", "receiver"):
            member = origin("cart." + role, {"entry": a})
            ctx["members"].append(
                dict(
                    role=role,
                    selection=member["selection"],
                    context=identify(member["context"]),
                )
            )
    if mode == "mirror":
        ctx["structure"] = label("reflected")
    if mode in ("union", "pick", "drop", "agree", "many"):
        method.update(kind="merge", ancestor=dict(selection=None, portable={}))
        before["stop"] = b
        after["stop"] = b
        if mode == "many":
            origins.append(origin("cart.three", {"turn": other}))
            after["turn"] = other
        if mode in ("pick", "agree"):
            before["entry"] = a if mode == "agree" else other
        if mode == "pick":
            method["resolve"]["entry"] = identify(origins[0]["selection"])
        if mode == "drop":
            method["ancestor"] = dict(selection=label("shared"), portable={"gate": b})
            before["gate"] = b
    for source in origins:
        method["sources"].append(
            dict(
                origin=identify(source),
                relation="mirror" if mode == "mirror" else "same",
                mapping=label(source["selection"]["subject"] + ".map"),
            )
        )
    target = unit(ctx, after)
    target["local"] = label(ctx["subject"] + ".new.fit")
    decision = dict(
        history=[seed(ctx, base)],
        base=copy.deepcopy(base),
        candidate=copy.deepcopy(base),
        change=copy.deepcopy(vector["change"]),
        selection=dict(vector["promote"], subject=ctx["subject"], domain=ctx["domain"]),
        review=copy.deepcopy(vector["review"]),
    )
    evidence = []
    change, review = decision["change"], decision["review"]
    rows = [(x, x["group"], "base") for x in change["practice"]]
    for trial in review["trials"]:
        rows.extend(
            [
                (trial["before"], trial["group"], "base"),
                (trial["after"], trial["group"], "candidate"),
            ]
        )
    for obs, group, side in rows:
        name = obs["run"]
        evidence.append(
            dict(
                group=group,
                context=identify(ctx),
                release_id=side,
                run=name,
                trace=label(name + ".trace"),
                joint=label(name + ".joint") if ctx["members"] else None,
            )
        )
    return dict(
        collective="1",
        decision=decision,
        context=ctx,
        base_unit=unit(ctx, before),
        unit=target,
        method=method,
        origins=origins,
        evidence=evidence,
    )


def link(v, edits, identify, patch):
    """Only repair references not explicitly overridden by a case."""

    def put(path, value):
        if path not in edits:
            patch(v, {path: value})

    for i, origin in enumerate(v["origins"]):
        p = f"origins.{i}"
        put(p + ".unit.context", identify(origin["context"]))
        put(p + ".release.artifacts.memory", identify(origin["unit"]))
        put(p + ".selection.release_id", identify(origin["release"]))
        if i < len(v["method"]["sources"]):
            put(f"method.sources.{i}.origin", identify(origin))
    ctx = identify(v["context"])
    for name in ("unit", "base_unit"):
        put(f"{name}.context", ctx)
    d = v["decision"]
    put("decision.base.artifacts.memory", identify(v["base_unit"]))
    put("decision.history.0.release_id", identify(d["base"]))
    put("decision.candidate.parent", identify(d["base"]))
    put("decision.candidate.artifacts.memory", identify(v["unit"]))
    put("decision.selection.previous", identify(d["history"][0]))
    put("decision.change.parent", identify(d["history"][0]))
    put("decision.change.method", identify(v["method"]))
    put("decision.change.candidate", identify(d["candidate"]))
    put("decision.selection.release_id", identify(d["candidate"]))
    refs = [f"decision.change.practice.{i}" for i in range(len(d["change"]["practice"]))]
    refs += [
        f"decision.review.trials.{i}.{side}"
        for i in range(len(d["review"]["trials"]))
        for side in ("before", "after")
    ]
    for i, (ref, e) in enumerate(zip(refs, v["evidence"], strict=False)):
        if e["release_id"] in ("base", "candidate"):
            put(f"evidence.{i}.release_id", identify(d[e["release_id"]]))
        put(f"evidence.{i}.context", ctx)
        put(ref + ".evidence", identify(e))
    put("decision.review.change", identify(d["change"]))
    put("decision.selection.review", identify(d["review"]))


def vectors(read, identify, patch, dump):
    table = read("profiles/learning/collective-v1-cases.json")
    spec = read("profiles/learning/collective-v1.json")
    learning = read("profiles/learning/learning-v1.json")
    base = read("profiles/runtime/lock-v1-cases.json")["sample"]["release"]
    source = read("profiles/learning/learning-v1-cases.json")["sample"]
    seen = set()
    for name, description, mode, edits, error in table["cases"]:
        if name in seen or (error and error not in spec["errors"] + learning["errors"]):
            raise ValueError(f"invalid collective case {name}")
        seen.add(name)
        data = sample(mode, base, source, identify)
        if edits.get("$repeat"):
            data["origins"][1] = copy.deepcopy(data["origins"][0])
        patch(data, edits)
        link(data, edits, identify, patch)
        raw = dump(data)
        if "$raw" in edits:
            old, new = edits["$raw"]
            if old not in raw or "\n" in new or "\r" in new:
                raise ValueError(f"invalid raw edit {name}")
            raw = raw.replace(old, new, 1)
        accepted = table["accepted"][name] if error is None else None
        yield name, description, [raw], [dict(error=error, accepted=accepted)]
