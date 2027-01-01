"""Independent, single-domain reference for the Component 1 offline traces."""

import json
import re
import unittest
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from pathlib import Path


def token(value):
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_.-]+", value) is not None


@dataclass
class Entry:
    name: str
    requires: list[str]
    phase: str = "waiting"
    pins: tuple[str, ...] = ()
    starting: bool = False  # A revoked startup still owes its terminal result.


class Domain:
    def __init__(self):
        self.entries = {}   # installation alias -> Entry
        self.calls = {}     # in-flight call ticket -> installation alias
        self.cleanups = {}  # current cleanup ticket -> installation alias

    def install(self, alias, name, requires):
        if not token(name) or not isinstance(requires, list) or not all(map(token, requires)):
            return "reject"
        declared = {entry.name: entry.requires for entry in self.entries.values()}
        if name in declared or len(set(requires)) != len(requires):
            return "reject"
        # Missing names are leaves until a later installation closes a cycle.
        declared[name] = requires
        try:
            TopologicalSorter(declared).prepare()
        except CycleError:
            return "reject"
        self.entries[alias] = Entry(name, requires)
        return "ok"

    def retire(self, alias):
        # Only committed edges propagate loss, never a waiting declaration.
        closing = {alias}
        bound = {a: entry.pins for a, entry in self.entries.items()}
        for a in TopologicalSorter(bound).static_order():
            if a in closing or closing.intersection(bound[a]):
                closing.add(a)
                entry = self.entries[a]
                if entry.phase in ("waiting", "starting", "ready"):
                    entry.phase = "draining"

    def step(self, op, target, *args):
        entries = self.entries
        if op == "install":
            return self.install(target, *args)
        if op == "lookup":
            return next((a for a, e in entries.items()
                         if e.name == target and e.phase == "ready"), "none")
        if op == "access":
            owner = self.calls.get(target)
            return owner if owner in entries and entries[owner].phase == "ready" else "reject"
        if op == "finish":
            return "ok" if self.calls.pop(target, None) is not None else "reject"
        if op == "cleaned":
            result, = args
            if target not in self.cleanups or result not in ("unknown", "failed", "done"):
                return "reject"
            if result == "unknown":
                return "ok"
            owner = self.cleanups.pop(target)
            if result == "done":
                del entries[owner]
            else:
                entries[owner].phase = "failed"
            return "ok"

        if target not in entries:
            return "reject"
        entry = entries[target]
        if op == "phase":
            return entry.phase
        if op == "start":
            pins, = args
            if entry.phase != "waiting" or any(
                a not in entries or entries[a].phase != "ready" for a in pins
            ) or [entries[a].name for a in pins] != entry.requires:
                return "reject"
            entry.pins = tuple(pins)
            entry.starting = True
            entry.phase = "starting"
        elif op == "started":
            success, = args
            if not entry.starting or type(success) is not bool:
                return "reject"
            entry.starting = False
            entry.phase = "ready" if success and entry.phase == "starting" else "draining"
        elif op == "retire":
            self.retire(target)
        elif op == "begin":
            if entry.phase != "ready":
                return "reject"
            self.calls[args[0]] = target
        elif op == "cleanup":
            if (entry.phase not in ("draining", "failed") or entry.starting
                    or target in self.calls.values()
                    or any(target in e.pins for e in entries.values())):
                return "reject"
            entry.phase = "cleaning"
            self.cleanups[args[0]] = target
        else:
            raise ValueError(op)
        return "ok"


class ComponentCases(unittest.TestCase):
    def test_traces(self):
        path = (Path(__file__).resolve().parents[1] / "profiles/runtime/component-v1-cases.json")
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["component"], "1")
        self.assertTrue(data["cases"])
        seen = set()
        for case in data["cases"]:
            self.assertNotIn(case["id"], seen)
            seen.add(case["id"])
            with self.subTest(case=case["id"]):
                domain = Domain()
                aliases = set()
                self.assertTrue(case["steps"])
                for i, (*action, expected) in enumerate(case["steps"], 1):
                    self.assertEqual(domain.step(*action), expected, f"step {i} {action}")
                    if expected == "ok" and action[0] in ("install", "begin", "cleanup"):
                        alias = action[1] if action[0] == "install" else action[2]
                        self.assertNotIn(alias, aliases, f"reused alias at step {i}")
                        aliases.add(alias)


if __name__ == "__main__":
    unittest.main()
