"""Offline lookups for Weftlark topics and base traces. No adapter or network."""

import argparse
import json
import re
import sys
from pathlib import Path

if __package__:
    from . import conformance as c
else:
    if __name__ == "__main__":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    import conformance as c

ROOT = c.ROOT / "reference"
DRAFT = "https://json-schema.org/draft/2020-12/schema"
BASE = c.WIRE["version"]
FORMAT = "1"
OPERATIONS = tuple(c.WIRE["operations"])


def ns_pattern():
    """Match canonical decimal strings up to NS_MAX, without float conversion."""
    limit = str(c.NS_MAX)
    choices = ["0", f"[1-9][0-9]{{0,{len(limit) - 2}}}"]
    # For equal length, select the first digit strictly smaller than the limit.
    for i, digit in enumerate(limit):
        lo, hi = int(i == 0), int(digit) - 1
        if hi >= lo:
            smaller = str(lo) if lo == hi else f"[{lo}-{hi}]"
            choices.append(limit[:i] + smaller + f"[0-9]{{{len(limit) - i - 1}}}")
    return "^(?:" + "|".join([*choices, limit]) + ")$"


def schema(kind):
    """Self-contained JSON Schema. Only include definitions used by this root."""
    defs = {}

    def ref(name):
        if name not in defs:
            defs[name] = definition(name)
        return {"$ref": "#/$defs/" + name}

    def record(fields, op=None):
        return {
            "type": "object",
            "additionalProperties": False,
            "required": list(fields),
            "properties": {
                key: {"const": op} if key == "op" else ref(value)
                for key, value in fields.items()
            },
        }

    def definition(name):
        if name in c.WIRE["enums"]:
            return {"type": "string", "enum": c.WIRE["enums"][name]}
        if name == "version":
            return {"const": BASE}
        if name == "token":
            return {"type": "string", "minLength": 1, "not": {"pattern": "[^A-Za-z0-9_.-]"}}
        if name == "ns":
            # Some regexp engines accept a trailing newline before $.
            return {"type": "string", "not": {"pattern": "[^0-9]"}, "pattern": ns_pattern()}
        if name in c.INTEGER_BOUNDS:
            lo, hi = c.INTEGER_BOUNDS[name]
            return {"type": "integer", "minimum": lo, "maximum": hi}
        if name == "bool":
            return {"type": "boolean"}
        if name in ("axis", "input", "write"):
            return record(c.WIRE[name])
        if name in ("axes", "vector", "inputs", "readings"):
            item = {"axes": "axis", "inputs": "input"}.get(name, "i32")
            return {"type": "array", "items": ref(item),
                    "minItems": int(name in ("axes", "vector"))}
        if name == "optional_write":
            return {"anyOf": [{"type": "null"}, ref("write")]}
        raise ValueError(f"undefined wire type {name}")

    if kind == "event":
        variants = []
        for op in OPERATIONS:
            defs["op_" + op] = record(c.input_fields(op), op)
            variants.append(ref("op_" + op))
        root = {"oneOf": variants}
    elif kind == "reply":
        root = record(c.WIRE["result"])
    else:
        raise ValueError(f"unknown schema {kind}")
    return {
        "$schema": DRAFT, "title": f"Weftlark {BASE} base {kind}",
        "description": "Parsed JSON shape only. Check raw JSON Lines, role, state and timing separately.",
        **root, "$defs": defs,
    }


def examples():
    """Keep original lines intact, even malformed JSON and duplicate keys."""
    cases, samples = {}, {}
    for key, description, inputs, outputs in c.traces():
        if key in cases:
            raise ValueError(f"duplicate reference case {key}")
        steps = []
        for n, (line, reply) in enumerate(zip(inputs, outputs, strict=True), 1):
            steps.append({"line": line, "expected": reply})
            if reply["ok"]:
                op = c.load(line)["op"]
                samples.setdefault(op, {"case": key, "step": n})
        cases[key] = {"base": BASE, "id": key, "description": description, "steps": steps}
    operations = {
        op: {"base": BASE, "op": op, "role": role,
             "fields": c.input_fields(op), "example": samples[op]}
        for op, (role, _) in c.WIRE["operations"].items()
    }
    return operations, cases


def catalog(operations, cases):
    return {
        "format": FORMAT,
        "base": BASE,
        "operations": list(operations),
        "cases": [{"id": key, "description": case["description"], "events": len(case["steps"])}
                  for key, case in cases.items()],
    }


def manual(operations):
    rows = [
        f"# Weftlark {BASE} · 基础事件速查",
        "",
        "[接入指南](../guides/getting-started.md) · [规范](../SPEC.md) · "
        "[机器查询](../AGENTS.md) · [字段表](../base/wire.json)",
        "",
        "由 `reference.py --write` 生成。每行列出全部必填字段，示例指向一次接受该事件的轨迹和行号，从 1 开始计数。",
        "Authorized role is checked at execution. The `local` configuration has no `by` field.",
        "",
        "| 操作 / op | 角色 / role | 字段 / required fields | 案例与行 / case, line |",
        "| --- | --- | --- | --- |",
    ]
    for op, entry in operations.items():
        example = entry["example"]
        names = ", ".join(entry["fields"])
        rows.append(f"| `{op}` | {entry['role']} | {names} | {example['case']}, {example['step']} |")
    return "\n".join(rows) + "\n"


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


# Paths may change independently of the base wire format. Keys are stable IDs.
SECTIONS = {"base": "base", "profiles": "profile", "examples": "example",
            "guides": "guide", "research": "research"}
SHARED_CHECKS = {
    "spec": "conformance", "scope-v1": "conformance",
    "membership-v1": "lifecycle", "use-v1": "lifecycle", "extensions": "lifecycle",
    "use-v2": "use2", "joint": "flow", "getting-started": "reference",
}


def topic_checks(key, root):
    if key == "formal":
        return ["formal/check.py", "formal/mutations.py"]
    name = SHARED_CHECKS.get(key, key.removesuffix("-v1").replace("-", "_"))
    path = f"checks/test_{name}.py"
    return [path] if (root / path).is_file() else []


def local_links(page):
    """Resolve repository-relative inline Markdown links, ignoring anchors and URLs."""
    for link in re.findall(r"\]\(([^)#\s]+)", page.read_text(encoding="utf-8")):
        if "://" not in link and not link.startswith("mailto:"):
            yield (page.parent / link).resolve()


def topics(root=c.ROOT):
    """Index each subject once. Normative dependencies remain in the documents."""
    root = root.resolve()
    pages = {root / "SPEC.md": "base", root / "FORMAL.md": "formal"}
    assets = []
    for section, kind in SECTIONS.items():
        for path in sorted((root / section).rglob("*")):
            if path.suffix == ".md" and path.name != "README.md":
                pages[path] = kind
            elif path.suffix == ".json":
                assets.append(path)

    keys = {page: page.stem.lower() for page in pages}
    entries = {}
    for page, kind in pages.items():
        key = keys[page]
        path = page.relative_to(root)
        if key in entries:
            raise ValueError(f"duplicate topic {key}: {entries[key]['document']}, {path}")
        if page.parent != root:
            depth = 3 if kind in ("profile", "example") else 2
            if len(path.parts) != depth or any(
                    not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", part)
                    for part in (*path.parts[:-1], page.stem)):
                raise ValueError(f"invalid topic path: {path}")
            version = re.search(r"-v([0-9]+)$", key)
            if (kind == "profile") != bool(version) or (version and version[1].startswith("0")):
                raise ValueError(f"invalid topic version: {path}")
        title = re.match(r"# ([^\n]+)", page.read_text(encoding="utf-8"))
        if not title:
            raise ValueError(f"missing topic title: {path}")
        entries[key] = {
            "kind": kind, "title": title[1].strip(), "document": path.as_posix(),
            "assets": [], "checks": topic_checks(key, root),
            "related": sorted({keys[p] for p in local_links(page) if p in keys and p != page}),
        }

    for asset in assets:
        path = asset.relative_to(root).as_posix()
        if path in ("base/wire.json", "base/suite.json"):
            owner = "spec"
        else:
            owners = [key for page, key in keys.items() if page.parent == asset.parent
                      and re.fullmatch(rf"{re.escape(key)}(?:-[a-z0-9]+)*", asset.stem)]
            if len(owners) != 1:
                raise ValueError(f"expected one topic for {path}, found {owners}")
            owner = owners[0]
        entries[owner]["assets"].append(path)
    return {"format": "1", "base": BASE, "topics": dict(sorted(entries.items()))}


def files():
    ops, cases = examples()
    return {
        "topics.json": encode(topics()),
        "catalog.json": encode(catalog(ops, cases)),
        "event.schema.json": encode(schema("event")),
        "reply.schema.json": encode(schema("reply")),
        "OPERATIONS.md": manual(ops),
    }


def check():
    stale = [name for name, body in files().items()
             if not (ROOT / name).is_file() or (ROOT / name).read_bytes() != body.encode()]
    if stale:
        raise ValueError(f"stale reference: {', '.join(stale)}. Run python3 -B reference.py --write")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--topics", action="store_true", help="list topics across the protocol")
    action.add_argument("--topic", metavar="ID", help="locate a topic, its materials and checks")
    action.add_argument("--catalog", action="store_true", help="list base operations and case IDs")
    action.add_argument("--operation", metavar="OP", help="show role, field types and a case locator")
    action.add_argument("--case", metavar="ID", help="show raw lines paired with independent answers")
    action.add_argument("--check", action="store_true", help="check the tracked reference for drift")
    action.add_argument("--write", action="store_true", help="refresh reference files after edits")
    args = parser.parse_args()
    if args.check:
        check()
    elif args.write:
        ROOT.mkdir(exist_ok=True)
        for name, body in files().items():
            (ROOT / name).write_bytes(body.encode())
    elif args.topics or args.topic is not None:
        result = topics()
        if args.topic is not None:
            if args.topic not in result["topics"]:
                parser.error(f"unknown topic {args.topic!r}. Use --topics")
            result = {"id": args.topic, **result["topics"][args.topic]}
        sys.stdout.buffer.write(encode(result).encode())
    else:
        ops, cases = examples()
        if args.catalog:
            result = catalog(ops, cases)
        else:
            name, group = (args.operation, ops) if args.operation is not None else (args.case, cases)
            if name not in group:
                parser.error(f"unknown name {name!r}. Use --catalog")
            result = group[name]
        sys.stdout.buffer.write(encode(result).encode())


if __name__ == "__main__":
    main()
