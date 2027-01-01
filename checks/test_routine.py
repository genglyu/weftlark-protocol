"""Independent, standard-library Routine 1 reader and labelled regression cases."""

import re
import unittest
from copy import deepcopy
from itertools import product

from . import conformance as c

MAX_NS = (1 << 63) - 1
MAX_COUNT = (1 << 32) - 1
MIN_VALUE, MAX_VALUE = -(1 << 31), (1 << 31) - 1
MISMATCH = "0" * 64
INVALID = "invalid_routine"


def require(ok):
    if not ok:
        raise ValueError("malformed routine")


def row(obj, tokens="", **kinds):
    kinds.update(dict.fromkeys(tokens.split(), "token"))
    require(type(obj) is dict and obj.keys() == kinds.keys())
    for key, kind in kinds.items():
        item = obj[key]
        if kind in (dict, list):
            require(type(item) is kind)
        elif kind == "digest":
            require(isinstance(item, str) and re.fullmatch(r"[a-f0-9]{64}", item))
        else:
            require(c.matches(kind, item))


def indexed(items):
    result = {}
    for item in items:
        require(type(item) is dict and c.matches("token", item.get("name")))
        require(item["name"] not in result)
        result[item["name"]] = item
    return result


def validate_action(action, writer):
    row(
        action,
        "name criterion",
        target="readings",
        step="readings",
        execution=list,
        outcome=list,
    )
    require(action["execution"] and action["outcome"])
    sources = {writer}
    for spec in action["execution"] + action["outcome"]:
        row(spec, "source unit", min="i32", max="i32")
        require(spec["source"] not in sources and spec["min"] <= spec["max"])
        sources.add(spec["source"])


def validate_effect(event):
    row(event, "op criterion", at_ns="ns", write="digest", readings=list)
    for reading in event["readings"]:
        if reading is not None:
            row(reading, "source unit", sampled_ns="ns", value="i32", proof="digest")


def classify(votes):
    if False in votes and True in votes:
        return "conflict"
    if None in votes:
        return "unknown"
    return "pass" if all(votes) else "fail"


def validate(data):
    """Check the complete document before comparing the pin or following any edge."""
    row(data, program=dict, pin="digest", run=dict, events=list)
    p, run = data["program"], data["run"]
    row(
        p,
        "v",
        inputs=list,
        axes=list,
        actions=list,
        nodes=list,
        limit="positive",
        tick_ns="ns",
        ttl_ns="ns",
        wait_ns="ns",
    )
    require(p["v"] == "routine.1")
    require(0 < int(p["tick_ns"]) < min(int(p["ttl_ns"]), int(p["wait_ns"])))
    inputs, axes, actions, nodes = (
        indexed(p[key]) for key in ("inputs", "axes", "actions", "nodes")
    )
    require(axes and actions and nodes)
    for signal in p["inputs"] + p["axes"]:
        row(signal, "name unit")
    row(
        run,
        "id resource task writer",
        generation="positive",
        starts_ns="ns",
        deadline_ns="ns",
        initial="readings",
    )
    require(
        int(run["starts_ns"]) < int(run["deadline_ns"]) and len(run["initial"]) == len(axes)
    )
    for action in actions.values():
        validate_action(action, run["writer"])
        require(len(action["target"]) == len(action["step"]) == len(axes))
        require(min(action["step"]) >= 0)
    position = {k: i for i, k in enumerate(nodes)}
    for key, node in nodes.items():
        op = node.get("op")
        if op == "if":
            row(node, "name op input yes no", at_least="i32")
            require(node["input"] in inputs)
            require(all(position.get(node[k], -1) > position[key] for k in ("yes", "no")))
        elif op == "call":
            row(node, "name op action pass fail")
            require(node["action"] in actions)
            require(node["pass"] in nodes and node["fail"] in nodes)
        else:
            row(node, "name op")
            require(op in ("ask", "finish"))
    for event in data["events"]:
        require(type(event) is dict)
        op = event.get("op")
        if op == "sense":
            row(
                event,
                "op",
                at_ns="ns",
                sampled_ns="ns",
                sample="positive",
                clear="bool",
                values="readings",
            )
            require(len(event["values"]) == len(inputs))
        elif op == "written":
            row(event, "op", at_ns="ns", ticket="digest", values="readings")
            require(len(event["values"]) == len(axes))
        elif op == "effect":
            validate_effect(event)
        else:
            row(event, "op", at_ns="ns")
            require(op in ("tick", "stop"))
    return inputs, actions, nodes


class Replay:
    """Pure replay. A proposed command never advances the program on its own."""

    def __init__(self, data, inputs, actions, nodes):
        p, run = data["program"], data["run"]
        self.inputs, self.actions, self.nodes = inputs, actions, nodes
        self.node = next(iter(nodes.values()))
        self.limit = p["limit"]
        self.tick, self.ttl, self.wait = (int(p[k + "_ns"]) for k in ("tick", "ttl", "wait"))
        self.deadline = int(run["deadline_ns"])
        self.begin = self.now = int(run["starts_ns"])
        self.previous = run["initial"]
        self.chain = c._id(dict(program=data["pin"], run=run))
        self.sample = self.count = 0
        self.evidence = set()
        self.state = "ready"

    def ask(self, reason):
        self.state = "ask"
        return dict(op="ask", reason=reason)

    def fresh(self, sampled):
        return self.begin <= sampled <= self.now < sampled + self.ttl

    def propose(self, sampled, event, path):
        if self.count == self.limit:
            return self.ask("limit")
        self.expires = min(self.deadline, self.begin + self.wait, sampled + self.ttl)
        if self.now + self.tick >= self.expires:
            return self.ask("window")
        self.count += 1
        self.sample = event["sample"]
        self.action = self.actions[self.node["action"]]
        # Clamp the target to the reachable interval, even across both signed extremes.
        self.values = [
            max(old - step, min(old + step, target))
            for old, step, target in zip(
                self.previous, self.action["step"], self.action["target"], strict=True
            )
        ]
        self.ticket = self.chain
        self.state = "proposed"
        return dict(
            op="call",
            path=path,
            action=self.action["name"],
            seq=self.count,
            ticket=self.ticket,
            values=self.values,
            expires_ns=str(self.expires),
        )

    def effect(self, e):
        expected = self.action["execution"] + self.action["outcome"]
        if (
            e["write"] != self.write
            or e["criterion"] != self.action["criterion"]
            or len(e["readings"]) != len(expected)
        ):
            return self.ask("mismatch")
        votes = []
        timestamps = []
        for spec, reading in zip(expected, e["readings"], strict=True):
            if reading is None:
                votes.append(None)
                continue
            if reading["proof"] in self.evidence or any(
                spec[k] != reading[k] for k in ("source", "unit")
            ):
                return self.ask("mismatch")
            self.evidence.add(reading["proof"])
            timestamps.append(int(reading["sampled_ns"]))
            votes.append(spec["min"] <= reading["value"] <= spec["max"])
        if not all(map(self.fresh, timestamps)):
            return self.ask("sample")
        split = len(self.action["execution"])
        execution, outcome = classify(votes[:split]), classify(votes[split:])
        if "conflict" in (execution, outcome):
            decision = self.ask("conflict")
        elif execution == "fail":
            decision = self.ask("unexecuted")
        elif "unknown" in (execution, outcome):
            decision = self.ask("unknown")
        else:
            self.node = self.nodes[self.node[outcome]]
            if self.node["op"] in ("ask", "finish"):
                decision = self.terminal()
            else:
                self.begin = self.now
                self.state = "ready"
                decision = dict(op="next", node=self.node["name"])
        return dict(decision, execution=execution, outcome=outcome)

    def terminal(self):
        if self.node["op"] == "ask":
            return self.ask("rule")
        self.state = "finish"
        return dict(op="finish")

    def receive(self, e):
        self.chain = c._id(dict(prior=self.chain, event=e))
        if self.state in ("ask", "finish"):
            return dict(op="ignored")
        if int(e["at_ns"]) < self.now:
            return self.ask("clock")
        self.now = int(e["at_ns"])
        op = e["op"]
        if op == "stop":
            return self.ask("stopped")
        if self.now >= self.deadline:
            return self.ask("deadline")
        if self.state == "proposed":
            if self.now + self.tick >= self.expires:
                return self.ask("window")
        elif self.now >= self.begin + self.wait:
            return self.ask("timeout")
        if op == "tick":
            return dict(op="idle")
        if op != {"ready": "sense", "proposed": "written", "written": "effect"}[self.state]:
            return self.ask("order")
        if op == "written":
            if e["ticket"] != self.ticket or e["values"] != self.values:
                return self.ask("mismatch")
            self.write = c._id(e)
            self.previous = self.values
            self.begin = self.now + self.tick
            self.state = "written"
            return dict(op="wait", write=self.write)
        if op == "effect":
            return self.effect(e)
        sampled = int(e["sampled_ns"])
        if e["sample"] <= self.sample or not self.fresh(sampled):
            return self.ask("sample")
        if not e["clear"]:
            return self.ask("blocked")
        frame = dict(zip(self.inputs, e["values"], strict=True))
        path = [self.node["name"]]
        while self.node["op"] == "if":
            branch = "yes" if frame[self.node["input"]] >= self.node["at_least"] else "no"
            self.node = self.nodes[self.node[branch]]
            path.append(self.node["name"])
        if self.node["op"] != "call":
            return self.terminal()
        return self.propose(sampled, e, path)


def review(text):
    try:
        obj = c.load(text)
        tables = validate(obj)
    except (ValueError, RecursionError):
        return dict(error=INVALID)
    if c._id(obj["program"]) != obj["pin"]:
        return dict(error="wrong_program")
    player = Replay(obj, *tables)
    log = [player.receive(e) for e in obj["events"]]
    return dict(state=player.state, log=log)


EXAMPLE = c.read("examples/decisions/routine-example.json")


def bind(doc):
    """Seal the deliberately chosen events without consulting the replay decisions."""
    doc["pin"] = c._id(doc["program"])
    prior = c._id(dict(program=doc["pin"], run=doc["run"]))
    ticket = write = None
    for e in doc["events"]:
        if e["op"] == "written":
            e["ticket"] = ticket
            write = c._id(e)
        elif e["op"] == "effect":
            e["write"] = write
        prior = c._id(dict(prior=prior, event=e))
        if e["op"] == "sense":
            ticket = prior
    return doc


def sense(at=12, sampled=11, seq=1, signals=(1, 20, 1)):
    return dict(
        op="sense",
        at_ns=str(at),
        sampled_ns=str(sampled),
        sample=seq,
        clear=True,
        values=list(signals),
    )


def short(rounds=1):
    """First cycle: valid until 18, written at 14, evidence allowed from 16."""
    d = deepcopy(EXAMPLE)
    d["run"].update(starts_ns="10", deadline_ns="100", writer="device")
    p = d["program"]
    p.update(tick_ns="2", wait_ns="12", ttl_ns="7", limit=2)
    for action in p["actions"]:
        for role in ("execution", "outcome"):
            action[role] = [
                dict(source=role + str(i), unit="u", min=1, max=2) for i in range(3)
            ]
    action = p["actions"][0]
    events = d["events"] = []
    for i in range(rounds):
        t = 10 + i * 10
        readings = [
            dict(
                source=spec["source"],
                unit="u",
                value=1 + j % 2,
                sampled_ns=str(t + 6),
                proof=c._id([i, j]),
            )
            for j, spec in enumerate(action["execution"] + action["outcome"])
        ]
        events.extend(
            [
                sense(t + 2, t + 1, i + 1),
                dict(op="written", at_ns=str(t + 4), values=[10 * (i + 1), 0]),
                dict(
                    op="effect",
                    at_ns=str(t + 7),
                    criterion=action["criterion"],
                    readings=readings,
                ),
            ]
        )
    return bind(d)


def changed(doc, path, value):
    other = deepcopy(doc)
    c._patch(other, {path: value})
    return other


def variants():
    for size in range(len(EXAMPLE["events"]) + 1):
        partial = dict(EXAMPLE, events=EXAMPLE["events"][:size])
        yield (
            f"prefix-{size}",
            partial,
            ("ready", "proposed", "written")[size % 3] if size < 9 else "finish",
        )
    for present, aligned, force in product((0, 1), (0, 1), (-1, 39, 40, 89, 90)):
        d = short(0)
        d["events"].append(sense(signals=(present, force, aligned)))
        allowed = present and aligned and force < 90
        yield f"if-{present}-{aligned}-{force}", d, "proposed" if allowed else "rule"

    d = short()
    for size, op, t, want in (
        (0, "stop", 9, "clock"),
        (0, "stop", 100, "stopped"),
        (0, "tick", 100, "deadline"),
        (0, "tick", 21, "ready"),
        (0, "tick", 22, "timeout"),
        (1, "tick", 15, "proposed"),
        (1, "tick", 16, "window"),
        (1, "stop", 16, "stopped"),
        (2, "tick", 27, "written"),
        (2, "tick", 28, "timeout"),
        (2, "stop", 100, "stopped"),
        (3, "tick", 28, "ready"),
        (3, "tick", 29, "timeout"),
    ):
        e = dict(op=op, at_ns=str(t))
        yield f"{op}-{size}-{t}", dict(d, events=d["events"][:size] + [e]), want
    for size, index in ((0, 1), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1)):
        e = dict(d["events"][index], at_ns=str(12 + 2 * size))
        yield f"order-{size}-{index}", dict(d, events=d["events"][:size] + [e]), "order"

    for path, value, want in (
        ("events.0.sampled_ns", "9", "sample"),
        ("events.0.sampled_ns", "13", "sample"),
        ("events.0.clear", False, "blocked"),
        ("events.0.at_ns", "16", "window"),
        ("events.0.at_ns", "18", "sample"),
        ("events.1.at_ns", "11", "clock"),
        ("events.1.at_ns", "16", "window"),
        ("events.1.values.1", 5, "mismatch"),
        ("events.1.ticket", MISMATCH, "mismatch"),
        ("events.2.write", MISMATCH, "mismatch"),
        ("events.2.criterion", "wrong", "mismatch"),
        ("events.2.readings", [], "mismatch"),
        ("events.2.readings.0.unit", "wrong", "mismatch"),
        ("events.2.readings.0.source", "execution1", "mismatch"),
        ("events.2.readings.5.proof", d["events"][2]["readings"][0]["proof"], "mismatch"),
        ("events.2.readings.0.sampled_ns", "15", "sample"),
        ("events.2.readings.5.sampled_ns", "18", "sample"),
        ("events.2.at_ns", "16", "ready"),
        ("events.2.at_ns", "22", "ready"),
        ("events.2.at_ns", "23", "sample"),
        ("events.2.at_ns", "28", "timeout"),
    ):
        yield f"{path}-{value}", changed(d, path, value), want
    for e, want in (
        (sense(17, 17, 2), "proposed"),
        (sense(17, 16, 2), "sample"),
        (sense(18, 18, 1), "sample"),
        (sense(18, 18, MAX_COUNT), "proposed"),
    ):
        yield f"repeat-{e['sampled_ns']}-{e['sample']}", dict(d, events=d["events"] + [e]), want

    competing = changed(d, "events.2.readings.0.sampled_ns", "15")
    yield (
        "binding-before-age",
        changed(competing, "events.2.readings.5.unit", "other"),
        "mismatch",
    )
    yield "age-before-missing", changed(competing, "events.2.readings.1", None), "sample"
    blocked = changed(d, "events.0.clear", False)
    yield "sample-before-blocked", changed(blocked, "events.0.sampled_ns", "9"), "sample"
    yield (
        "delayed-exit",
        dict(blocked, events=blocked["events"] + [dict(op="tick", at_ns="100")]),
        "blocked",
    )
    yield (
        "long-observation-list",
        changed(d, "events.2.readings", d["events"][2]["readings"] + [None]),
        "mismatch",
    )

    for key, value in (
        ("id", "other"),
        ("resource", "arm"),
        ("task", "place"),
        ("generation", MAX_COUNT),
        ("writer", "another"),
        ("starts_ns", "9"),
        ("deadline_ns", "99"),
        ("initial", [1, 0]),
    ):
        yield f"context-{key}", changed(d, "run." + key, value), "mismatch"
    alt = changed(d, "program.actions.0.target.0", 41)
    yield "old-approval", alt, "wrong_program"
    yield "old-ticket", dict(alt, pin=c._id(alt["program"])), "mismatch"
    yield "old-write", changed(d, "events.1.at_ns", "13"), "mismatch"
    for where in (0, 1, 2, 3):
        row = short(2)
        row["events"].insert(where, dict(op="tick", at_ns=("11", "13", "15", "17")[where]))
        yield f"missing-history-{where}", row, "mismatch"
    row = short(2)
    row["events"].insert(1, dict(op="tick", at_ns="13"))
    row["events"].insert(3, dict(op="tick", at_ns="15"))
    yield "interleaved-polls", bind(row), "ready"
    row = short(2)
    first = row["events"][2]["readings"][0]
    yield "same-grade-old-history", changed(row, "events.2.readings.0.value", 2), "mismatch"
    yield (
        "proof-used-twice",
        changed(row, "events.5.readings.4.proof", first["proof"]),
        "mismatch",
    )
    yield "limit", dict(row, events=row["events"] + [sense(32, 31, 3)]), "limit"
    yield (
        "finish-ignores-clock",
        dict(EXAMPLE, events=EXAMPLE["events"] + [dict(op="stop", at_ns="0")]),
        "finish",
    )


def wide(inputs, axes):
    d = short()
    p = d["program"]

    def channels(n):
        return [dict(name=f"n{i}", unit="u") for i in range(n)]

    p.update(inputs=channels(inputs), axes=channels(axes), limit=MAX_COUNT)
    action = p["actions"][0]
    p["actions"] = [action]
    p["nodes"] = [
        dict(name="pinch", op="call", action="pinch", **{"pass": "pinch", "fail": "pinch"})
    ]
    if inputs:
        p["nodes"].insert(
            0,
            dict(
                name="check",
                op="if",
                input=f"n{inputs - 1}",
                at_least=MAX_VALUE,
                yes="pinch",
                no="stop",
            ),
        )
        p["nodes"].append(dict(name="stop", op="ask"))

    def repeat(pattern):
        return [pattern[i % len(pattern)] for i in range(axes)]

    d["run"]["initial"] = repeat([MIN_VALUE, MAX_VALUE, 31])
    action.update(
        target=repeat([MAX_VALUE, MIN_VALUE, -31]), step=repeat([MAX_VALUE, MAX_VALUE, 0])
    )
    d["events"][0].update(
        values=[0] * (inputs - 1) + ([MAX_VALUE] if inputs else []), sample=MAX_COUNT
    )
    d["events"][1]["values"] = repeat([-1, 0, 31])
    return bind(d)


def program_cases():
    for n, m in ((0, 1), (1, 65), (67, 2), (40, 41)):
        yield f"dimensions-{n}-{m}", wide(n, m), "ready"
    for terminal, want in (("ask", "rule"), ("finish", "finish")):
        d = short()
        d["program"]["nodes"] = [dict(name="end", op=terminal)]
        yield f"empty-{terminal}", bind(dict(d, events=[])), "ready"
        yield f"entry-{terminal}", bind(d), want
    # Same action at two nodes. A verified failed outcome takes the recovery edge.
    d = short(2)
    nodes = indexed(d["program"]["nodes"])
    nodes["close"]["fail"] = "raise"
    nodes["raise"]["action"] = "pinch"
    for reading in d["events"][2]["readings"][3:]:
        reading["value"] = 3
    yield "reuse-and-recover", bind(d), "finish"
    d = short(2)
    indexed(d["program"]["nodes"])["close"]["pass"] = "close"
    d["events"][3]["values"] = [0, 90, 0]
    yield "self-call", bind(d), "ready"
    d = short()
    d["program"]["limit"] = 1
    d["events"].append(sense(22, 21, 2, signals=(1, 90, 1)))
    yield "guard-before-limit", bind(d), "rule"
    d = short()
    d["program"]["limit"] = 1
    indexed(d["program"]["nodes"])["guard"]["yes"] = "done"
    d["events"].append(sense(22, 21, 2, signals=(1, 90, 1)))
    yield "finish-before-limit", bind(d), "finish"
    for wait, deadline, when, want in (
        ("6", "100", 14, "window"),
        ("7", "100", 14, "written"),
        ("12", "16", 14, "window"),
        ("12", "17", 14, "written"),
        ("12", "100", 15, "written"),
    ):
        d = short()
        d["program"]["wait_ns"] = wait
        d["run"]["deadline_ns"] = deadline
        d["events"] = d["events"][:2]
        d["events"][1]["at_ns"] = str(when)
        yield f"bounds-{wait}-{deadline}-{when}", bind(d), want
    for tick, want in ((2, "proposed"), (MAX_NS - 1, "window")):
        d = short(0)
        d["run"].update(starts_ns=str(MAX_NS - 4), deadline_ns=str(MAX_NS))
        d["program"].update(tick_ns=str(tick), wait_ns=str(MAX_NS), ttl_ns=str(MAX_NS))
        d["events"] = [sense(MAX_NS - 3, MAX_NS - 4)]
        yield f"large-time-{tick}", bind(d), want


def vote_cases():
    """All present, absent and contradicted combinations for two groups of three."""
    d = short()
    readings = d["events"][2]["readings"]

    def expected(values):
        if 0 in values and 1 in values:
            return "conflict"
        if None in values:
            return "unknown"
        return "pass" if sum(values) == 3 else "fail"

    for values in product((None, 0, 1), repeat=6):
        e, o = expected(values[:3]), expected(values[3:])
        if "conflict" in (e, o):
            result = "conflict"
        elif e == "fail":
            result = "unexecuted"
        elif "unknown" in (e, o):
            result = "unknown"
        else:
            result = "ready" if o == "pass" else "rule"
        d["events"][2]["readings"] = [
            None if v is None else dict(r, value=v)
            for r, v in zip(readings, values, strict=True)
        ]
        yield str(values), c.dump(d), result, e, o


def status(reply):
    if "error" in reply:
        return reply["error"]
    if reply["state"] == "ask":
        return next(r["reason"] for r in reply["log"] if r["op"] == "ask")
    return reply["state"]


def invalid_cases():
    d = short()
    d["events"].extend([dict(op=op, at_ns="20") for op in ("tick", "stop")])
    # Delete each required key and add one forbidden key per object shape.
    for path in (
        "",
        "run",
        "program",
        "program.inputs.0",
        "program.axes.0",
        "program.actions.0",
        "program.actions.0.execution.0",
        "program.nodes.0",
        "program.nodes.4",
        "program.nodes.6",
        "program.nodes.7",
        "events.0",
        "events.1",
        "events.2",
        "events.2.readings.0",
        "events.3",
        "events.4",
    ):
        obj = d
        for part in path.split(".") if path else ():
            obj = obj[int(part)] if isinstance(obj, list) else obj[part]
        for key in (*obj, "extra"):
            field = f"{path}.{key}" if path else key
            yield field, c.dump(changed(d, field, False if key == "extra" else "$delete"))
    for path, value in (
        ("pin", "A" * 64),
        ("run.id", ""),
        ("run.resource", "bad name"),
        ("run.generation", True),
        ("run.generation", 0),
        ("run.generation", MAX_COUNT + 1),
        ("run.initial", [1]),
        ("run.starts_ns", "100"),
        ("run.starts_ns", "09"),
        ("run.deadline_ns", str(MAX_NS + 1)),
        ("program.v", "routine.2"),
        ("program.axes", []),
        ("program.inputs.2.name", "force"),
        ("program.axes.1.name", "close"),
        ("program.axes.1.unit", "μm"),
        ("program.tick_ns", "0"),
        ("program.tick_ns", "7"),
        ("program.wait_ns", "2"),
        ("program.limit", 0),
        ("program.actions", []),
        ("program.actions.1.name", "pinch"),
        ("program.actions.0.step.0", -1),
        ("program.actions.1.target", []),
        ("program.actions.1.step.1", MAX_VALUE + 1),
        ("program.actions.0.execution", []),
        ("program.actions.0.outcome", []),
        ("program.actions.0.outcome.1.source", "device"),
        ("program.actions.0.outcome.1.source", "execution0"),
        ("program.actions.1.execution.2.source", "execution0"),
        ("program.actions.1.execution.2.min", 3),
        ("program.nodes", []),
        ("program.nodes.2.name", "see"),
        ("program.nodes.0.op", "jump"),
        ("program.nodes.0.input", "absent"),
        ("program.nodes.0.yes", "see"),
        ("program.nodes.3.no", "pose"),
        ("program.nodes.3.yes", "absent"),
        ("program.nodes.5.pass", "absent"),
        ("program.nodes.5.action", "absent"),
        ("program.nodes.0.at_least", MIN_VALUE - 1),
        ("events.0.clear", 1),
        ("events.0.sample", 0),
        ("events.0.sampled_ns", 10),
        ("events.0.values", [1, 2]),
        ("events.1.values.0", False),
        ("events.1.values.1", 1.0),
        ("events.2.grade", "pass"),
        ("events.2.readings.0.value", True),
        ("events.2.readings.0.proof", None),
        ("events.2.readings.0.sampled_ns", "-1"),
        ("events.4.op", "write"),
        ("events.4.at_ns", "1e3"),
    ):
        yield f"invalid-{path}-{value}", c.dump(changed(d, path, value))
    old = dict(d["events"][2], grade="pass", sampled_ns="16")
    del old["readings"]
    yield "grade-only", c.dump(changed(d, "events.2", old))
    yield "after-finish", c.dump(dict(EXAMPLE, events=EXAMPLE["events"] + [{"op": "tick"}]))
    raw = c.dump(d)
    yield "repeated-key", raw.replace('"pin":', '"pin":null,"pin":', 1)
    yield "nested-escape", raw.replace('"op":', r'"\u006fp":"sense","op":', 1)
    yield "exponent", raw.replace('"sample":1', '"sample":1e0', 1)
    yield "decimal-zero", raw.replace('"initial":[0,0]', '"initial":[-0.0,0]', 1)
    yield "negative-exponent-zero", raw.replace('"initial":[0,0]', '"initial":[-0e0,0]', 1)
    yield "truncated", raw[:-1]


def cases():
    for fn in (variants, program_cases):
        for name, obj, want in fn():
            yield name, c.dump(obj), want
    yield (
        "negative-zero",
        c.dump(EXAMPLE).replace('"initial":[0,0]', '"initial":[-0,0]'),
        "finish",
    )
    yield "key-order", c.dump(EXAMPLE, sort_keys=True), "finish"
    for name, text, want, _, _ in vote_cases():
        yield name, text, want
    for name, text in invalid_cases():
        yield name, text, INVALID


class RoutineTests(unittest.TestCase):
    def test_guide_and_example(self):
        root = c.ROOT / "examples/decisions"
        links = set(
            re.findall(r"\]\(([^)#]+)", (root / "routine.md").read_text(encoding="utf-8"))
        )
        self.assertIn("routine-example.json", links)
        for name in links:
            if "://" not in name:
                self.assertTrue((root / name).is_file(), name)
        self.assertEqual(EXAMPLE, bind(deepcopy(EXAMPLE)))
        reply = review(c.dump(EXAMPLE))
        self.assertEqual(reply["state"], "finish")
        for i, (name, target, end) in enumerate(
            (("close", [10, 0], 6), ("close", [20, 0], 10), ("raise", [20, 25], 14))
        ):
            proposal, receipt, result = reply["log"][i * 3 : i * 3 + 3]
            written, effect = EXAMPLE["events"][i * 3 + 1 : i * 3 + 3]
            self.assertEqual(
                proposal,
                dict(
                    op="call",
                    path=["see", "pose", "guard", "contact", name],
                    action="lift" if i == 2 else "pinch",
                    seq=i + 1,
                    ticket=written["ticket"],
                    values=target,
                    expires_ns=str(end * 1_000_000),
                ),
            )
            self.assertEqual(receipt, dict(op="wait", write=effect["write"]))
            transition = dict(op="finish") if i == 2 else dict(op="next", node="see")
            self.assertEqual(result, dict(transition, execution="pass", outcome="pass"))

    def test_cases_keep_their_independent_labels(self):
        for name, text, want in cases():
            with self.subTest(case=name):
                reply = review(text)
                self.assertEqual(status(reply), want)
                if want in (INVALID, "wrong_program"):
                    self.assertEqual(reply, dict(error=want))
                else:
                    self.assertEqual(len(reply["log"]), len(c.load(text)["events"]))

    def test_all_two_group_votes(self):
        for name, text, want, execution, outcome in vote_cases():
            with self.subTest(votes=name):
                last = review(text)["log"][-1]
                transition = (
                    dict(op="next", node="see")
                    if want == "ready"
                    else dict(op="ask", reason=want)
                )
                self.assertEqual(last, dict(transition, execution=execution, outcome=outcome))

    def test_branch_thresholds(self):
        for force, call in ((39, "pinch"), (40, "lift"), (89, "lift"), (90, None)):
            row = short(0)
            row["events"] = [sense(signals=(1, force, 1))]
            event = review(c.dump(row))["log"][0]
            self.assertEqual(event.get("action"), call)
            if not call:
                self.assertEqual(event, dict(op="ask", reason="rule"))

    def test_failure_recovery_requires_a_new_frame(self):
        d = next(d for name, d, _ in program_cases() if name == "reuse-and-recover")
        log = review(c.dump(d))["log"]
        self.assertEqual(
            log[2], dict(op="next", node="raise", execution="pass", outcome="fail")
        )
        self.assertEqual([log[0]["action"], log[3]["action"]], ["pinch", "pinch"])
        self.assertEqual(log[3]["path"], ["raise"])
        self.assertEqual(log[3]["values"], [20, 0])
        d["events"][3]["sample"] = 1
        self.assertEqual(status(review(c.dump(d))), "sample")

    def test_no_result_from_ack_or_misattributed_sensor(self):
        d = short()
        self.assertEqual(status(review(c.dump(dict(d, events=d["events"][:2])))), "written")
        d["events"][2]["readings"][-1]["source"] = "device"
        d["events"].append(dict(op="tick", at_ns="200"))
        self.assertEqual(
            review(c.dump(d))["log"][2:],
            [dict(op="ask", reason="mismatch"), dict(op="ignored")],
        )
