"""Independent Sensor View 1 transcripts for synthetic, synchronous readings."""
from pathlib import Path
import sys
import unittest

if __package__:
    from . import conformance as c
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import conformance as c


TABLE = c.read("profiles/planning/sensor-view-v1-cases.json")
BINDING = {"run", "view", "epoch", "clock"}
CHANNEL = {"name": "token", "min": "i32", "max": "i32", "required": "bool"}


def require(condition):
    if not condition:
        raise ValueError("invalid sensor input")


def fields(obj, keys):
    require(isinstance(obj, dict) and obj.keys() == keys)


def install(plan):
    fields(plan, BINDING | {"period_ns", "ttl_ns", "channels"})
    require(all(c.matches("token", plan[k]) for k in BINDING))
    for k in ("period_ns", "ttl_ns"):
        require(c.matches("ns", plan[k]) and int(plan[k]) > 0)
    channels = plan["channels"]
    require(isinstance(channels, list) and channels)
    for ch in channels:
        require(c.record(CHANNEL, ch) and ch["min"] <= ch["max"])
    require(len({ch["name"] for ch in channels}) == len(channels))


def project(plan, packet, index, last):
    fields(packet, {"now_ns", "frame"})
    frame = packet["frame"]
    fields(frame, BINDING | {"source", "seq", "sampled_ns", "values"})
    require(all(frame[k] == plan[k] for k in BINDING))
    require(frame["source"] == "measurement")
    require(c.matches("positive", frame["seq"]) and frame["seq"] == index)
    require(c.matches("ns", frame["sampled_ns"]) and c.matches("ns", packet["now_ns"]))
    sampled, now = int(frame["sampled_ns"]), int(packet["now_ns"])
    require(sampled == (index - 1) * int(plan["period_ns"]))
    require(now >= last and 0 <= now - sampled < int(plan["ttl_ns"]))
    require(isinstance(frame["values"], list))
    values = []
    for ch, item in zip(plan["channels"], frame["values"], strict=True):
        fields(item, {"name", "value"})
        require(item["name"] == ch["name"])
        value = item["value"]
        if value is None:
            require(not ch["required"])
        else:
            require(c.matches("i32", value) and ch["min"] <= value <= ch["max"])
        values.append(value)
    return now, dict(seq=index, sampled_ns=str(sampled), values=values)


def answers(lines):
    """There is exactly one installation per transcript, even when it fails."""
    closed = False
    last = 0
    for index, raw in enumerate(lines):
        if closed:
            yield dict(error="closed", sample=None)
            continue
        try:
            packet = c.load(raw)
            if index == 0:
                install(packet)
                plan, sample = packet, None
            else:
                last, sample = project(plan, packet, index, last)
        except (ValueError, RecursionError):
            closed = True
            yield dict(error="invalid_frame" if index else "invalid_view", sample=None)
        else:
            yield dict(error=None, sample=sample)


def line(item):
    # Strings in the fixture preserve malformed JSON and duplicate keys verbatim.
    return item if isinstance(item, str) else c.dump(item)


def invalid_views(plan):
    for key in plan:
        yield "omit_" + key, {k: v for k, v in plan.items() if k != key}
    for key in sorted(BINDING):
        for i, value in enumerate(("", "a/b", "δ", 1, None)):
            yield f"{key}_{i}", plan | {key: value}
    for key in ("ttl_ns", "period_ns"):
        for i, value in enumerate(("0", "01", "1.0", str(2**63), 10, True)):
            yield f"{key}_{i}", plan | {key: value}
    yield "seed", plan | {"seed": 42}
    yield "duplicate_run", c.dump(plan).replace('"run":', '"run":"r7","run":')
    yield "not_array", plan | {"channels": {}}
    ch = plan["channels"][0]
    for key in ch:
        yield "channel_omit_" + key, plan | {"channels": [{k: v for k, v in ch.items() if k != key}]}
    for key, value in (
        ("name", ""), ("min", -2**31 - 1), ("max", 2**31), ("min", 6),
        ("required", 1), ("max", True), ("bias", 0),
    ):
        yield f"channel_{key}_{value}", plan | {"channels": [ch | {key: value}]}
    yield "duplicate_min", c.dump(plan).replace('"min":', '"min":-5,"min":', 1)
    yield "byte_order_mark", "\ufeff" + c.dump(plan)


def invalid_frames(packet):
    frame = packet["frame"]
    yield "outside_frame", packet | {"truth": {}}
    yield "omit_frame", {"now_ns": "0"}
    yield "omit_now", {"frame": frame}
    for i, value in enumerate((0, True, "00", "-1", str(2**63))):
        yield f"now_{i}", packet | {"now_ns": value}
    for key in frame:
        yield "omit_" + key, packet | {"frame": {k: v for k, v in frame.items() if k != key}}
    for key in sorted(BINDING):
        yield "other_" + key, packet | {"frame": frame | {key: frame[key].upper()}}
    for source in ("forecast", "replay", "receipt", "Measurement"):
        yield source, packet | {"frame": frame | {"source": source}}
    for i, value in enumerate((True, 1.0, "1", 0, 2, 2**32)):
        yield f"seq_{i}", packet | {"frame": frame | {"seq": value}}
    for i, value in enumerate(("1", 0, "00", "-0", str(2**63))):
        yield f"sampled_{i}", packet | {"frame": frame | {"sampled_ns": value}}
    x, gauge = frame["values"]
    for i, values in enumerate((
        {}, [], [x, gauge, x], [x, x], [x, {"name": "gauge"}],
        [x, gauge | {"name": "Gauge"}], [x | {"raw": 0}, gauge],
    )):
        yield f"channels_{i}", packet | {"frame": frame | {"values": values}}
    for i, value in enumerate((False, 0.0, "0", -6, 6, 2**31, -2**31 - 1)):
        yield f"value_{i}", packet | {"frame": frame | {"values": [x | {"value": value}, gauge]}}
    raw = c.dump(packet)
    yield "non_integer_literal", raw.replace('"value":-5', '"value":-5e0')
    yield "duplicate_value", raw.replace('"value":-5', '"value":0,"value":-5')
    yield "duplicate_now", raw.replace('"now_ns":', '"now_ns":"0","now_ns":')
    yield "empty_line", ""


def transcripts():
    data, replies = TABLE["lines"], TABLE["replies"]
    for name, inputs, outputs in TABLE["cases"]:
        yield name, [line(data[k]) for k in inputs], [replies[k] for k in outputs]
    plan, first = data["plan"], data["first"]
    ready, closed = replies["ready"], replies["closed"]
    for name, bad in invalid_views(plan):
        yield "view_" + name, [line(bad), line(plan)], [replies["invalid_view"], closed]
    for name, bad in invalid_frames(first):
        yield "frame_" + name, [line(plan), line(bad), line(first)], [
            ready, replies["invalid_frame"], closed
        ]

    # Neither the token prefix nor a small fixed channel capacity may identify a view.
    names = ["axis." + "z" * 64 + str(i) for i in range(4097)]
    channels = [dict(name=name, min=i, max=i, required=False) for i, name in enumerate(names)]
    values = [i if i % 2 == 0 else None for i in range(len(names))]
    items = [dict(name=n, value=v) for n, v in zip(names, values, strict=True)]
    wide = line(plan | {"channels": channels})
    frame = first["frame"] | {"values": items}
    yield "large_projection", [wide, line(first | {"frame": frame})], [
        ready, dict(error=None, sample=dict(seq=1, sampled_ns="0", values=values))
    ]
    items[-1]["name"] = names[-2]
    yield "last_channel_wrong", [wide, line(first | {"frame": frame})], [
        ready, replies["invalid_frame"]
    ]
    raw = line(data["third"]).replace('"value":0', '"value":-0')
    yield "negative_zero", [line(plan), line(first), line(data["second"]), raw], [
        ready, replies["first"], replies["second"], replies["third"]
    ]


class SensorViewTests(unittest.TestCase):
    def test_transcripts(self):
        names = set()
        for name, inputs, expected in transcripts():
            with self.subTest(case=name):
                self.assertNotIn(name, names)
                names.add(name)
                self.assertEqual(len(inputs), len(expected))
                self.assertEqual(c.dump(list(answers(inputs)), sort_keys=True),
                                 c.dump(expected, sort_keys=True))

    def test_closed_even_after_valid_reinstallation(self):
        lines = TABLE["lines"]
        for bad in ("", "null", "[1]", "true", "{}", "{", "1e10"):
            for prefix in ([], [line(lines["plan"])], [line(lines[k]) for k in ("plan", "first")]):
                tail = [bad, line(lines["plan"]), line(lines["first"]), bad]
                result = list(answers(prefix + tail))[-4:]
                self.assertEqual([r["error"] for r in result], [
                    "invalid_frame" if prefix else "invalid_view", "closed", "closed", "closed"
                ])
                self.assertTrue(all(r["sample"] is None for r in result))


def compare(command):
    count = total = 0
    for name, inputs, expected in transcripts():
        if c.dump(list(answers(inputs)), sort_keys=True) != c.dump(expected, sort_keys=True):
            raise ValueError(f"{name}: reference differs from fixed replies")
        try:
            c.check(command, inputs, expected, timeout=30, offline=True)
        except ValueError as exc:
            raise ValueError(f"{name}: {exc}") from exc
        count += 1
        total += len(inputs)
    print(f"Sensor View 1 matched {count} transcripts and {total} replies")


if __name__ == "__main__":
    if sys.argv[1:] == ["--stdin"]:
        for result in answers(sys.stdin):
            print(c.dump(result), flush=True)
    elif len(sys.argv) > 2 and sys.argv[1] == "--":
        compare(sys.argv[2:])
    else:
        unittest.main()
