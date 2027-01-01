"""Run the portable Weftlark traces against a JSON Lines adapter (Python 3.10+).

This runner checks recorded answers. It contains no control policy or state machine.
"""

import argparse
import copy
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__" and not __package__:
    # The stand-alone checker also supports python -I (no script directory).
    sys.path.insert(0, str(ROOT))


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def load(text):
    return json.loads(text, object_pairs_hook=unique)


def read(name):
    return load((ROOT / name).read_text(encoding="utf-8"))


def dump(value, *, sort_keys=False):
    return json.dumps(value, separators=(",", ":"), allow_nan=False, sort_keys=sort_keys)


WIRE = read("base/wire.json")
INTEGER_BOUNDS = {
    "positive": (1, 2**32 - 1),
    "u32": (0, 2**32 - 1),
    "i32": (-(2**31), 2**31 - 1),
    "step": (1, 2**31 - 1),
}
NS_MAX = 2**63 - 1


def matches(kind, value):
    if kind in WIRE["enums"]:
        return value in WIRE["enums"][kind]
    if kind == "version":
        return value == WIRE["version"]
    if kind == "token":
        return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]+", value)
    if kind == "ns":
        return (
            isinstance(value, str)
            and re.fullmatch(r"0|[1-9][0-9]{0,18}", value)
            and int(value) <= NS_MAX
        )
    if kind == "bool":
        return type(value) is bool
    if kind in INTEGER_BOUNDS:
        lo, hi = INTEGER_BOUNDS[kind]
        return type(value) is int and lo <= value <= hi
    if kind in ("axes", "vector", "inputs", "readings"):
        fields = {"axes": WIRE["axis"], "inputs": WIRE["input"]}.get(kind)
        return (
            isinstance(value, list)
            and (kind in ("inputs", "readings") or bool(value))
            and all(record(fields, x) if fields else matches("i32", x) for x in value)
        )
    if kind == "optional_write":
        return value is None or record(WIRE["write"], value)
    raise ValueError(f"undefined wire type {kind}")


def record(fields, obj):
    return (
        isinstance(obj, dict)
        and fields.keys() == obj.keys()
        and all(matches(kind, obj[key]) for key, kind in fields.items())
    )


def input_fields(op):
    """All required fields for a known base operation, before role/state checks."""
    fields = WIRE["common"] | WIRE["operations"][op][1]
    if op != "configure":
        fields.update(WIRE["timed"])
    if op not in WIRE["resource_only"]:
        fields.update(WIRE["key"])
    if op in WIRE["measured"]:
        fields.update(WIRE["measurement"])
    return fields


def valid_input(obj):
    if not isinstance(obj, dict) or not isinstance(obj.get("op"), str):
        return False
    op = obj["op"]
    return op in WIRE["operations"] and record(input_fields(op), obj)


def traces():
    if WIRE["version"] != (ROOT / "VERSION").read_text().strip():
        raise ValueError("VERSION and wire.json disagree")
    suite = read("base/suite.json")
    used, ids = set(), set()
    for case in suite["cases"]:
        name = case["id"]
        if name in ids or not case["steps"]:
            raise ValueError(f"duplicate or empty case {name}")
        ids.add(name)
        inputs, outputs = [], []
        for step in case["steps"]:
            frame, state, code, *writes = step
            used.add(frame)
            obj = suite["frames"][frame]
            raw = obj if isinstance(obj, str) else dump(obj)
            if "\n" in raw or "\r" in raw:
                raise ValueError(f"{frame} contains multiple lines")
            parsed = None
            try:
                parsed = load(raw)
                valid = valid_input(parsed)
            except ValueError:
                valid = False
            if valid != (code not in ("invalid_event", "unsupported_version")):
                raise ValueError(f"unexpected wire shape for {frame}")
            reply = {
                **suite["states"][state],
                "ok": code == "ok",
                "code": code,
                "write": writes[0] if writes else None,
            }
            if len(writes) > 1 or not record(WIRE["result"], reply):
                raise ValueError(f"invalid expectation for {name} {frame}")
            if bool(writes) != (code == "ok" and parsed["op"] == "commit"):
                raise ValueError(f"missing or unexpected write for {name} {frame}")
            inputs.append(raw)
            outputs.append(reply)
        yield name, case["description"], inputs, outputs
    if used != suite["frames"].keys():
        raise ValueError(f"unused frames {suite['frames'].keys() - used}")
    if not set(WIRE["operations"]).issubset(
        obj["op"] for obj in suite["frames"].values() if isinstance(obj, dict)
    ):
        raise ValueError("operations missing from the suite")


    yield from dimension_traces(suite)


def dimension_traces(suite):
    """Expand scale samples. The expected decisions come from dimensions.json."""
    table = read("base/dimensions.json")
    frames = suite["frames"]
    for name, m, n, description in table["cases"]:
        prefix = "robot.cell.assembly.front.left.controller."
        resource = prefix + "joint"
        axes = [dict(frames["config"]["axes"][0], name=prefix + str(i)) for i in range(n)]
        signals = [dict(name=prefix + str(i), unit="raw") for i in range(m)]
        config = dict(frames["config"], resource=resource, axes=axes, inputs=signals)
        grant = dict(frames["grant"], resource=resource, lower=[-50]*n, upper=[50]*n)
        obs = dict(frames["o1"], resource=resource, values=list(range(m)))
        values = [(i % 21) - 10 for i in range(n - 1)] + [19]
        proposal = dict(frames["p1"], resource=resource, values=values)
        signal = {"name": "left", "unit": "raw"}
        records = {
            "duplicate_axis": dict(config, axes=axes + axes[:1]),
            "duplicate_input": dict(config, inputs=[signal, signal]),
            "configure": config,
            "extra_bound": dict(grant, lower=[-50]*(n+1)),
            "grant": grant,
            "other_resource": dict(obs, resource=prefix+"other"),
            "extra_reading": dict(obs, values=obs["values"] + [0]),
            "observe": obs,
            "extra_axis": dict(proposal, values=values + [0]),
            "last_limit": dict(proposal, values=values[:-1]+[51]),
            "last_step": dict(proposal, values=values[:-1]+[21]),
            "propose": proposal,
            "commit": dict(frames["c1"], resource=resource),
        }
        inputs, outputs = [], []
        for step, state, code in table["steps"]:
            if not valid_input(records[step]):
                raise ValueError(f"invalid dimension input {name}/{step}")
            write = None
            if step == "commit" and code == "ok":
                write = {"seq": 1, "ends_ns": "5", "values": values}
            reply = dict(suite["states"][state], code=code, ok=code=="ok", write=write)
            if not record(WIRE["result"], reply):
                raise ValueError(f"invalid dimension output {name}/{step}")
            inputs.append(dump(records[step]))
            outputs.append(reply)
        yield name, description, inputs, outputs


def scoped_traces():
    spec, vectors = read("profiles/runtime/scope-v1.json"), read("profiles/runtime/scope-v1-cases.json")
    table = read("base/suite.json")
    receiver = vectors["receiver"]
    by_op = {op: name for name, ops in spec["sources"].items() for op in ops}
    if (
        by_op.keys() != WIRE["operations"].keys()
        or sum(map(len, spec["sources"].values())) != len(by_op)
        or spec["base"] != WIRE["version"]
        or receiver["scope"] != spec["scope"]
    ):
        raise ValueError("scope and base wire definitions disagree")
    names = {case["id"]: [step[0] for step in case["steps"]] for case in table["cases"]}
    baseline = {key: (incoming, expected) for key, _, incoming, expected in traces()}
    seen = set()
    for case in vectors["cases"]:
        key = case["base"]
        if case["id"] in seen:
            raise ValueError("duplicate scope case")
        seen.add(case["id"])
        inputs, outputs = [], []
        for name, raw, result in zip(names[key], *baseline[key], strict=True):
            event = load(raw)
            packet = dict(receiver, source=by_op[event["op"]], event=event)
            for trigger, changes, error in case["before"]:
                if names[key].count(trigger) != 1 or error not in spec["errors"]:
                    raise ValueError(f"invalid injection {case['id']} {trigger}")
                if name == trigger:
                    inputs.append(dump(packet | changes))
                    outputs.append(dict(receiver, error=error, result=None))
            inputs.append(dump(packet))
            outputs.append(dict(receiver, error=None, result=result))
        yield case["id"], case["description"], inputs, outputs


def _patch(data, changes):
    for path, value in changes.items():
        if path.startswith("$"):
            continue
        *parts, key = path.split(".")
        target = data
        for step in parts:
            target = target[int(step) if isinstance(target, list) else step]
        if isinstance(target, list):
            key = int(key)
        if value == "$delete":
            del target[key]
        else:
            target[key] = value


def _id(obj):
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def membership_traces():
    """Expand named events, declared claim sets and explicit expected changes."""
    spec, vectors = read("profiles/runtime/membership-v1.json"), read("profiles/runtime/membership-v1-cases.json")
    seen = set()
    for name, description, steps, changes, expected in vectors["cases"]:
        if name in seen:
            raise ValueError(f"duplicate membership case {name}")
        seen.add(name)
        data = copy.deepcopy(vectors)
        _patch(data, changes)
        scope = _id(data["scope"])
        for selection in data["selections"].values():
            selection.setdefault("scope", scope)
        events, results = [], []
        for key, at, *args in steps:
            event = dict(data["events"][key], at_ns=str(at))
            event.setdefault("scope", scope)
            if "selection" in event:
                event["selection"] = data["selections"][event["selection"]]
            if "job" in event:
                event.setdefault("pin", _id(data["selections"][event["job"]]))
            events.append(event)
            code = args[0] if args else "ok"
            until = None
            if type(code) is int:
                until, code = str(code), "ok"
            if code not in spec["codes"]:
                raise ValueError(f"invalid membership code {name}")
            retired = args[1].split() if len(args) > 1 else []
            results.append(dict(code=code, retired=retired, until_ns=until))
        line = dump(dict(scope=data["scope"], events=events))
        if "$raw" in changes:
            before, after = changes["$raw"]
            if before not in line or "\n" in after or "\r" in after:
                raise ValueError(f"invalid raw change {name}")
            line = line.replace(before, after, 1)
        if expected == "invalid_membership":
            reply = dict.fromkeys(spec["output"])
            reply["error"] = expected
        else:
            held = {claim: job for job in expected["active"] + expected["retiring"]
                    for claim in data["selections"][job]["claims"]}
            reply = dict(error=None, results=results, held=held, **expected)
        yield name, description, [line], [reply]


def execution_data(stem):
    return read(f"profiles/execution/{stem}.json"), read(f"profiles/execution/{stem}-cases.json")


def use_traces():
    return _use_traces("use")


def use2_traces():
    return _use_traces("use2")


def _use_traces(profile):
    """Expand hand-labelled use windows and identity links, without a decision rule."""
    stem = "use-v2" if profile == "use2" else "use-v1"
    spec, vectors = execution_data(stem)
    original = _id(vectors["sample"]["intent"])
    grades = {r: k for k, rs in spec["reasons"].items() for r in rs}
    states = {r: k for k, rs in spec["write_reasons"].items() for r in rs}

    def decision(value, opened=True):
        reason, _, name = value.partition("/")
        end = reason if reason.isdigit() else None
        if end is not None:
            reason = "ok"
        return dict(open=opened, verdict=grades[reason], reason=reason,
                    condition=name or None, next_ns=end)

    seen = set()
    for name, description, changes, expected in vectors["cases"]:
        if name in seen:
            raise ValueError(f"duplicate use case {name}")
        seen.add(name)
        data = copy.deepcopy(vectors["sample"])
        if isinstance(expected, list):
            opened, first, write, *watch = expected
            data["watch"] = data["watch"][:len(watch)]
            result = dict(error=None, first=decision(first, opened),
                          actual=dict(state=states[write], reason=write),
                          watch=[decision(*x) if isinstance(x, list) else decision(x) for x in watch])
        elif expected == "invalid_use":
            result = dict(error=expected, first=None, actual=None, watch=None)
        else:
            raise ValueError(f"invalid use result {name}")
        _patch(data, changes)
        key = _id(data["intent"])
        for check in [data["first"], *data["watch"]]:
            check.setdefault("current", original if changes.get("$old") else key)
            # Only expand explicit links so a missing seal stays missing.
            if profile == "use2" and isinstance(check.get("coverage"), dict):
                for guard, evidence in check["coverage"].items():
                    link = evidence.get("seal") if isinstance(evidence, dict) else None
                    if link in ("$seal", "$old_seal"):
                        source = original if link == "$old_seal" else key
                        evidence["seal"] = _id({"guard": guard, "intent": source})
        if data["actual"] is not None:
            data["actual"].setdefault("intent", key)
        line = dump(data)
        if "$raw" in changes:
            before, after = changes["$raw"]
            if before not in line or "\n" in after or "\r" in after:
                raise ValueError(f"invalid raw change {name}")
            line = line.replace(before, after, 1)
        yield name, description, [line], [result]


def capability_traces():
    """Expand links only. The corpus names the chosen steps, times and refusals."""
    spec, vectors = read("profiles/runtime/capability-v1.json"), read("profiles/runtime/capability-v1-cases.json")
    seen = set()
    for name, description, changes, answer in vectors["cases"]:
        if name in seen:
            raise ValueError(f"duplicate capability case {name}")
        seen.add(name)
        data = copy.deepcopy(vectors["sample"])
        for dst, src in changes.get("$copy", {}).items():
            for section in ("offers", "checks"):
                data[section][dst] = copy.deepcopy(data[section][src])
        _patch(data, changes)
        for key, check in data["checks"].items():
            check.update(scope=_id(data["scope"]), offer=_id({"id": key, "offer": data["offers"][key]}))
        _patch(data, changes.get("$post", {}))
        line = dump(data)
        if "$raw" in changes:
            before, after = changes["$raw"]
            if before not in line or "\n" in after or "\r" in after:
                raise ValueError(f"invalid raw change {name}")
            line = line.replace(before, after, 1)
        error, reasons, plan, plan_id = None, [], None, None
        if "steps" in answer:
            steps = []
            for key in answer["steps"]:
                check = data["checks"][key]
                steps.append(dict(provider=key, offer=check["offer"], proof=_id(check)))
            plan = dict(capability="1", scope=_id(data["scope"]), goal=_id(data["goal"]),
                        steps=steps, delay_ns=answer["delay_ns"], until_ns=answer["until_ns"])
            plan_id = _id(plan)
        else:
            error, reasons = answer["error"], answer.get("reasons", [])
            if (error not in spec["errors"] or (error == "unavailable") != bool(reasons)
                    or reasons != sorted(set(reasons)) or not set(reasons) <= set(spec["reasons"])):
                raise ValueError(f"invalid capability answer {name}")
        yield name, description, [line], [dict(error=error, reasons=reasons, plan=plan, plan_id=plan_id)]


def authoring_traces():
    """Keep the original offer and the delivered bytes independent of the author."""
    spec, vectors = read("profiles/learning/authoring-v1.json"), read("profiles/learning/authoring-v1-cases.json")
    seen = set()
    for name, description, changes, error, proposal_id in vectors["cases"]:
        if (name in seen or (error is not None and error not in spec["errors"])
                or (error is None) == (proposal_id is None)):
            raise ValueError(f"invalid authoring case {name}")
        seen.add(name)
        data = copy.deepcopy(vectors["sample"])
        _patch(data, changes)
        line = dump(data)
        if "$raw" in changes:
            before, after = changes["$raw"]
            if before not in line or "\n" in after or "\r" in after:
                raise ValueError(f"invalid raw change {name}")
            line = line.replace(before, after, 1)
        yield name, description, [line], [{"error": error, "proposal_id": proposal_id}]


def learning_traces():
    """Link the input records. Acceptance and error codes come from the fixtures."""
    spec, vectors = read("profiles/learning/learning-v1.json"), read("profiles/learning/learning-v1-cases.json")
    base = read("profiles/runtime/lock-v1-cases.json")["sample"]["release"]
    seen = set()
    for name, description, action, changes, error in vectors["cases"]:
        if name in seen or (error is not None and error not in spec["errors"]):
            raise ValueError(f"invalid learning case {name}")
        seen.add(name)
        sample = copy.deepcopy(vectors["sample"])
        past = ["seed", "promote", "rollback"]
        index = len(past) if changes.get("$after_rollback") else past.index(action)
        data = {
            "history": [copy.deepcopy(sample[k]) for k in past[:index]],
            "selection": sample[action],
            "change": None, "review": None, "base": None, "candidate": None,
        }
        if action == "promote":
            candidate = copy.deepcopy(base)
            candidate["parent"] = _id(base)
            candidate["artifacts"]["memory"] = sample["memory"]
            data.update(base=copy.deepcopy(base), candidate=candidate,
                        change=sample["change"], review=sample["review"])
        _patch(data, changes)
        if action == "promote" and changes:
            # Keep all unmodified links valid so deeper counterexamples reach their checks.
            for path, obj in (("change.candidate", "candidate"), ("selection.release_id", "candidate"),
                              ("review.change", "change"), ("selection.review", "review")):
                if path not in changes:
                    _patch(data, {path: _id(data[obj])})
        accepted = vectors["accepted"][action] if error is None else None
        yield name, description, [dump(data)], [{"error": error, "accepted": accepted}]


def forecast_traces():
    """Link question IDs. Expected decisions are supplied by the fixture."""
    spec, vectors = read("profiles/planning/forecast-v1.json"), read("profiles/planning/forecast-v1-cases.json")
    seen = set()
    for name, description, changes, error, stage, hint in vectors["cases"]:
        if name in seen or (error is not None and error not in spec["errors"]):
            raise ValueError(f"invalid forecast case {name}")
        seen.add(name)
        data = copy.deepcopy(vectors["sample"])
        _patch(data, changes)
        key = _id(data["query"])
        data.setdefault("current", key)
        old = _id(vectors["sample"]["query"])
        data["reply"].setdefault("query", old if changes.get("$old") else key)
        line = dump(data)
        if "$raw" in changes:
            before, after = changes["$raw"]
            if before not in line or "\n" in after or "\r" in after:
                raise ValueError(f"invalid raw change {name}")
            line = line.replace(before, after, 1)
        yield name, description, [line], [{"error": error, "stage": stage, "hint": hint}]


def sampling_traces():
    """Connect sampling identities. Each expected verdict comes from its test author."""
    yield from _linked_traces("sampling", "intent", "frame")


def residual_traces():
    """Freeze the pre-action prediction ID. Never derive outcome from values."""
    yield from _linked_traces("residual", "prediction", "write")


def _linked_traces(profile, source, reference):
    spec, vectors = execution_data(f"{profile}-v1")
    seen = set()
    for name, description, changes, error, state, reason in vectors["cases"]:
        if name in seen or (error is not None and error not in spec["errors"]):
            raise ValueError(f"invalid {profile} case {name}")
        seen.add(name)
        data = copy.deepcopy(vectors["sample"])
        _patch(data, changes)
        key = _id(data[source])
        data.setdefault("current", key)
        if isinstance(data.get(reference), dict):
            old_key = _id(vectors["sample"][source]) if changes.get("$old") else key
            data[reference].setdefault(source, old_key)
        line = dump(data)
        if "$raw" in changes:
            before, after = changes["$raw"]
            if before not in line or "\n" in after or "\r" in after:
                raise ValueError(f"invalid raw change {name}")
            line = line.replace(before, after, 1)
        yield name, description, [line], [{"error": error, "state": state, "reason": reason}]


def transition_traces():
    """Expand authored decision sequences, keeping expected outcomes independent of timing."""
    spec, vectors = read("profiles/execution/transition-v1.json"), read("profiles/execution/transition-v1-cases.json")
    seen = set()
    states = {r: k for k, reasons in spec["reasons"].items() for r in reasons}
    for name, description, size, changes, expected in vectors["cases"]:
        if name in seen or not 1 <= size <= len(vectors["sample"]["checks"]):
            raise ValueError(f"invalid transition case {name}")
        seen.add(name)
        data = copy.deepcopy(vectors["sample"])
        data["checks"] = data["checks"][:size]
        count = changes.get("$steps", 0)
        if not 0 <= count <= len(vectors["transfer"]):
            raise ValueError(f"invalid transfer size {name}")
        if count:
            data["transfer"] = copy.deepcopy(vectors["transfer"][:count])
        _patch(data, changes)
        key = _id(data["intent"])
        checks = data["checks"] + [s["check"] for s in data.get("transfer", [])]
        for step in checks:
            if isinstance(step, dict):
                step.setdefault("current", key)
                if isinstance(step.get("reply"), dict):
                    step["reply"].setdefault("intent", key)
        line = dump(data)
        if "$raw" in changes:
            before, after = changes["$raw"]
            if before not in line or "\n" in after or "\r" in after:
                raise ValueError(f"invalid raw change {name}")
            line = line.replace(before, after, 1)
        if isinstance(expected, list) and len(expected) == size + count:
            records = [{"state": states[r], "reason": r} for r in expected]
            reply = {"error": None, "decisions": records}
        elif expected in spec["errors"]:
            reply = {"error": expected, "decisions": None}
        else:
            raise ValueError(f"invalid transition result {name}")
        yield name, description, [line], [reply]


def collective_traces():
    """Collective 1 extends a Learning 1 promotion with target and source records."""
    if __package__:
        from .checks.collective_vectors import vectors
    else:
        from checks.collective_vectors import vectors

    yield from vectors(read, _id, _patch, dump)


def lock_traces():
    """Expand the independent preflight cases without running a lock implementation."""
    spec, vectors = read("profiles/runtime/lock-v1.json"), read("profiles/runtime/lock-v1-cases.json")
    seen = set()
    for name, description, changes, error in vectors["cases"]:
        if name in seen or (error is not None and error not in spec["errors"]):
            raise ValueError(f"invalid lock case {name}")
        seen.add(name)
        data = copy.deepcopy(vectors["sample"])
        _patch(data, changes)
        line = dump(data)
        if "$raw" in changes:
            before, after = changes["$raw"]
            if before not in line or "\n" in after or "\r" in after:
                raise ValueError(f"invalid raw change {name}")
            line = line.replace(before, after, 1)
        reply = {
            "error": error,
            "release_id": data["binding"]["release_id"] if error is None else None,
            "binding_id": data["pin"] if error is None else None,
        }
        yield name, description, [line], [reply]


def valid_output(obj, scoped):
    if scoped:
        if not isinstance(obj, dict):
            return False
        if obj.get("error") is not None:
            return obj.get("result") is None
        obj = obj.get("result")
    return record(WIRE["result"], obj)


def check(command, inputs, outputs, timeout, scoped=False, offline=False):
    proc = subprocess.run(
        command,
        input=("\n".join(inputs) + "\n").encode("utf-8"),
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if proc.returncode:
        error = proc.stderr[:500].decode("utf-8", errors="replace")
        raise ValueError(f"exit {proc.returncode}, stderr {error}")
    # JSON Lines uses LF. A CR before it is JSON whitespace. Unicode line
    # separators inside a string are data, and an extra blank reply is an error.
    text = proc.stdout.decode("utf-8")
    lines = text.removesuffix("\n").split("\n") if text else []
    if len(lines) != len(outputs):
        raise ValueError(f"got {len(lines)} replies, expected {len(outputs)}")
    for n, (line, want) in enumerate(zip(lines, outputs, strict=True), start=1):
        got = load(line)
        if offline:
            # Python equality conflates true with 1. JSON types matter even
            # for profiles that do not use the base reply schema.
            valid = dump(got, sort_keys=True) == dump(want, sort_keys=True)
        else:
            valid = got == want and valid_output(got, scoped)
        if not valid:
            raise ValueError(
                f"step {n}\n  input {inputs[n - 1]}\n  want  {dump(want)}\n  got   {line[:500]}"
            )


def check_example(command, name, line, expected, reference):
    """Keep the published answer, independent reader and one fresh process in agreement."""
    if dump(reference(line), sort_keys=True) != dump(expected, sort_keys=True):
        raise ValueError(f"{name}: reference answer differs from fixture")
    try:
        check(command, [line], [expected], timeout=30, offline=True)
    except ValueError as exc:
        raise ValueError(f"{name}: {exc}") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--list", action="store_true", help="show cases")
    action.add_argument("--emit", action="store_true", help="print inputs for one case")
    action.add_argument("--expect", action="store_true", help="print replies for one case")
    action.add_argument("--lint", action="store_true", help="check the corpus only")
    parser.add_argument("--case", help="one case ID, e.g. C2-01")
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument(
        "--scope", action="store_true", help="test Scope 1 (simulation, trial.1)"
    )
    profile.add_argument("--lock", action="store_true", help="test Lock 1 preflight")
    profile.add_argument("--learning", action="store_true", help="test Learning 1 choices")
    profile.add_argument("--authoring", action="store_true", help="test Authoring 1 deliveries")
    profile.add_argument("--capability", action="store_true", help="test Capability 1 composition")
    profile.add_argument("--use", action="store_true", help="test Use 1 first write and supervision")
    profile.add_argument("--use2", action="store_true", help="test Use 2 guard coverage")
    profile.add_argument("--membership", action="store_true", help="test Membership 1 hot plug")
    profile.add_argument("--sampling", action="store_true", help="test Sampling 1 decisions")
    profile.add_argument("--residual", action="store_true", help="test Residual 1 comparisons")
    profile.add_argument("--transition", action="store_true", help="test Transition 1 consultations")
    profile.add_argument("--forecast", action="store_true", help="test Forecast 1 advice")
    profile.add_argument("--collective", action="store_true", help="test Collective 1 sharing")
    parser.add_argument("--timeout", type=float, default=10, help="seconds per trace")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="-- adapter [args ...]")
    args = parser.parse_args()
    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    if (args.emit or args.expect) and not args.case:
        parser.error("--emit and --expect require --case")
    if not (args.emit or args.expect or args.list or args.lint or cmd):
        parser.error("supply an adapter after --")
    if args.membership:
        suite, label = membership_traces(), " Membership 1"
    elif args.use:
        suite, label = use_traces(), " Use 1"
    elif args.use2:
        suite, label = use2_traces(), " Use 2"
    elif args.capability:
        suite, label = capability_traces(), " Capability 1"
    elif args.transition:
        suite, label = transition_traces(), " Transition 1"
    elif args.residual:
        suite, label = residual_traces(), " Residual 1"
    elif args.sampling:
        suite, label = sampling_traces(), " Sampling 1"
    elif args.forecast:
        suite, label = forecast_traces(), " Forecast 1"
    elif args.collective:
        suite, label = collective_traces(), " Collective 1"
    elif args.authoring:
        suite, label = authoring_traces(), " Authoring 1"
    elif args.learning:
        suite, label = learning_traces(), " Learning 1"
    elif args.lock:
        suite, label = lock_traces(), " Lock 1"
    elif args.scope:
        suite, label = scoped_traces(), " Scope 1"
    else:
        suite, label = traces(), ""
    selected = [trace for trace in suite if args.case in (None, trace[0])]
    if not selected:
        parser.error("no such case")
    failures = 0
    for name, description, inputs, outputs in selected:
        if args.list:
            print(name, description)
        elif args.emit:
            print(*inputs, sep="\n")
        elif args.expect:
            print(*(dump(obj) for obj in outputs), sep="\n")
        elif not args.lint:
            try:
                offline = any(
                    (
                        args.lock,
                        args.learning,
                        args.authoring,
                        args.capability,
                        args.use,
                        args.use2,
                        args.membership,
                        args.forecast,
                        args.collective,
                        args.sampling,
                        args.residual,
                        args.transition,
                    )
                )
                check(cmd, inputs, outputs, args.timeout, args.scope, offline)
            except (ValueError, subprocess.TimeoutExpired, OSError) as exc:
                failures += 1
                print(f"FAIL {name} {exc}", file=sys.stderr)
    if not (args.list or args.emit or args.expect):
        count = len(selected)
        events = sum(len(case[2]) for case in selected)
        print(
            f"Weftlark {WIRE['version']}{label}  {count - failures}/{count} cases "
            f"{'well-formed' if args.lint else 'passed'}, {events} events"
        )
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
