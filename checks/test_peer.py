"""Offline checks for the read-only peer example, independent of any framework."""

import re
import unittest
from collections import Counter
from copy import deepcopy
from itertools import combinations, pairwise, product

from . import conformance as c

ROOT = c.ROOT / "examples/cooperation"
ROLES = {
    # Each triple is (observer, observed object, subject of the assertion).
    "anchor": ("observer", "marker", "observer"),
    "relative": ("observer", "target", "target"),
    "witness": ("witness", "observer", "observer"),
}


def require(ok):
    if not ok:
        raise ValueError("invalid peer example")


def fields(obj, names):
    require(isinstance(obj, dict) and obj.keys() == set(names.split()))


def token(value):
    return c.matches("token", value)


def digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def ns(value):
    require(c.matches("ns", value))
    return int(value)


def ordered(values, valid):
    require(isinstance(values, list) and all(map(valid, values)))
    require(all(a < b for a, b in pairwise(values)))


def pair(row):
    return isinstance(row, list) and len(row) == 2 and all(map(token, row))


def provenance(obj):
    require(obj["raw"])
    ordered(obj["raw"], digest)
    if obj["roots"] is not None:
        require(obj["roots"])
        ordered(obj["roots"], token)


def dependency_roots(archive, providers):
    """Resolve approved leaves upwards. A gap or cycle leaves its dependents unresolved."""
    fields(archive, "assessment parents")
    parents = archive["parents"]
    require(digest(archive["assessment"]) and isinstance(parents, dict))
    for name, inputs in parents.items():
        require(token(name))
        ordered(inputs, token)
    known = {name: {name} for name, inputs in parents.items() if not inputs}
    while True:
        previous = len(known)
        for name, inputs in parents.items():
            if name not in known and all(key in known for key in inputs):
                known[name] = set().union(*(known[key] for key in inputs))
        if previous == len(known):
            break
    return {
        role: sorted(known[source]) if source in known else None
        for role, source in providers.items()
    }


def review(example):
    """Recompute this example's support sets. No decision here can authorize a write."""
    fields(example, "now_ns question deliveries")
    now = ns(example["now_ns"])
    q = example["question"]
    fields(
        q,
        "pin target observer marker witness frame alignment independence "
        "from_ns at_ns until_ns providers before raw roots",
    )
    people = [q[k] for k in ("target", "observer", "marker", "witness")]
    require(all(map(token, people)) and len(set(people)) == 4)
    require(token(q["frame"]) and digest(q["pin"]))
    require(all(q[k] is None or digest(q[k]) for k in ("alignment", "independence")))
    providers = q["providers"]
    fields(providers, "local anchor relative witness")
    require(all(map(token, providers.values())) and len(set(providers.values())) == 4)
    ordered(q["before"], token)
    provenance(q)
    result = dict(
        status="unknown", before=q["before"], visual=None, after=q["before"], selected=None
    )
    start, at, until = ns(q["from_ns"]), ns(q["at_ns"]), ns(q["until_ns"])
    question_id = c._id(q)
    facts = {name: {} for name in ROLES}
    vetoed = False
    require(isinstance(example["deliveries"], list))
    for delivery in example["deliveries"]:
        fields(delivery, "via received_ns fact")
        require(token(delivery["via"]))
        received = ns(delivery["received_ns"])
        f = delivery["fact"]
        fields(
            f,
            "question predicate provider observer observed applies_to support "
            "raw roots sampled_ns latest_ns until_ns",
        )
        p = f["predicate"]
        require(token(p) and p in ROLES and digest(f["question"]) and token(f["provider"]))
        roles = (f["observer"], f["observed"], f["applies_to"])
        require(all(map(token, roles)))
        ordered(f["support"], pair if p == "relative" else token)
        provenance(f)
        lo, hi, end = ns(f["sampled_ns"]), ns(f["latest_ns"]), ns(f["until_ns"])
        if not (
            f["question"] == question_id
            and f["provider"] == providers[p]
            and roles == tuple(q[k] for k in ROLES[p])
            and start <= lo <= hi <= at
            and hi <= received <= now < end
        ):
            vetoed = True
            continue
        # Route and arrival are local delivery metadata, never another observation.
        facts[p][c._id(f)] = f

    if not start <= at <= now < until or q["alignment"] is None:
        return result
    single = {p: next(iter(group.values())) for p, group in facts.items() if len(group) == 1}
    if any(len(group) > 1 for group in facts.values()):
        result["status"] = "conflict"
    if "anchor" not in single:
        return result
    a = single["anchor"]
    anchor = set(a["support"])
    witness = single.get("witness")
    places = set(witness["support"]) if witness else set()
    if anchor and places and anchor.isdisjoint(places):
        result["status"] = "conflict"
    if "relative" not in single:
        return result
    r = single["relative"]
    earliest = max(ns(f["sampled_ns"]) for f in (a, r))
    latest = min(ns(f["latest_ns"]) for f in (a, r))
    if earliest > latest and set(a["raw"]).intersection(r["raw"]):
        return dict(result, status="conflict")
    relation = r["support"]
    visual = sorted(
        {target for place, target in relation if place in anchor} & set(q["before"])
    )
    result["visual"] = visual
    if not q["before"] or not anchor or not relation:
        return result
    if not visual:
        return dict(result, status="conflict")
    if (
        vetoed
        or len(anchor) != 1
        or anchor != places
        or len(visual) != 1
        or not q["independence"]
    ):
        return result
    others = (q, a, r)
    for field in ("raw", "roots"):
        if not witness[field] or any(
            not o[field] or not set(witness[field]).isdisjoint(o[field]) for o in others
        ):
            return result
    return dict(result, status="conditional", after=visual, selected=visual[0])


def bind(example):
    """Re-link each test mutation when the query itself is intentionally changed."""
    pin = c._id(example["question"])
    for delivery in example["deliveries"]:
        delivery["fact"]["question"] = pin
    return example


def update_facts(example, predicate, **changes):
    """Change a fact consistently across every relay, without introducing a conflict."""
    for item in example["deliveries"]:
        if item["fact"]["predicate"] == predicate:
            item["fact"].update(changes)


def support_cases():
    """Enumerate every prior, anchor, witness and relation on the two bays."""

    def subsets(items):
        return [list(xs) for n in range(len(items) + 1) for xs in combinations(items, n)]

    sample = c.read("examples/cooperation/peer-example.json")
    bays = ("bay.left", "bay.right")
    targets = ("left.B", "right.B")
    pairs = [list(row) for row in product(bays, targets)]
    for before, a, w, r in product(
        subsets(targets), subsets(bays), subsets(bays), subsets(pairs)
    ):
        data = deepcopy(sample)
        data["question"]["before"] = before
        for predicate, support in (("anchor", a), ("witness", w), ("relative", r)):
            update_facts(data, predicate, support=support)
        # Check each target against possible observer locations independently of review().
        visible = [b for b in before if any([place, b] in r for place in a)]
        if len(a) == len(w) == len(visible) == 1 and a == w:
            status, after, selected = "conditional", visible, visible[0]
        else:
            disagree = a and w and not any(place in w for place in a)
            impossible = before and a and r and not visible
            status = "conflict" if disagree or impossible else "unknown"
            after, selected = before, None
        yield (
            bind(data),
            dict(status=status, before=before, visual=visible, after=after, selected=selected),
        )


class PeerExample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = c.read("examples/cooperation/peer-example.json")

    def check_withheld(self, data, status="unknown"):
        result = review(data)
        self.assertEqual(result["status"], status)
        self.assertEqual(result["before"], data["question"]["before"])
        self.assertEqual(result["after"], data["question"]["before"])
        self.assertIsNone(result["selected"])
        return result["visual"]

    def test_all_two_bay_support_sets(self):
        counts = Counter()
        for index, (data, expected) in enumerate(support_cases()):
            with self.subTest(index=index):
                self.assertEqual(review(data), expected)
                counts[expected["status"]] += 1
        self.assertEqual(counts, {"conditional": 48, "conflict": 254, "unknown": 722})

    def test_selected_providers_match_the_receiver_dependency_archive(self):
        archive = c.read("examples/cooperation/peer-dependencies.json")
        q = self.sample["question"]
        self.assertEqual(c._id(archive), q["independence"])
        roots = dependency_roots(archive, q["providers"])
        self.assertEqual(roots["local"], q["roots"])
        for item in self.sample["deliveries"]:
            fact = item["fact"]
            self.assertEqual(roots[fact["predicate"]], fact["roots"])
        # An unselected cycle cannot hide or invalidate these four selected paths.
        archive["parents"]["unused"] = ["unused"]
        self.assertEqual(dependency_roots(archive, q["providers"]), roots)

    def test_witness_depends_on_a_shared_survey_or_has_an_unresolved_branch(self):
        for issue in ("shared", "gap", "cycle"):
            with self.subTest(issue=issue):
                data = deepcopy(self.sample)
                q = data["question"]
                archive = c.read("examples/cooperation/peer-dependencies.json")
                parents = archive["parents"]
                if issue == "gap":
                    del parents["cabinet"]
                else:
                    parents["wire.survey"].append("layout" if issue == "shared" else "wire.bay")
                    parents["wire.survey"].sort()
                roots = dependency_roots(archive, q["providers"])
                # Reusing the old agreement or the old witness declaration would be stale.
                self.assertNotEqual(c._id(archive), q["independence"])
                self.assertNotEqual(roots["witness"], data["deliveries"][3]["fact"]["roots"])
                if issue == "shared":
                    self.assertEqual(set(roots["witness"]) & set(roots["anchor"]), {"layout"})
                else:
                    self.assertIsNone(roots["witness"])
                # Rebind to the new assessment so the refusal cannot be due to a stale seal.
                q["independence"] = c._id(archive)
                update_facts(data, "witness", roots=roots["witness"])
                self.assertEqual(self.check_withheld(bind(data)), ["left.B"])

    def test_links_and_read_only_ports(self):
        guide = (ROOT / "peer.md").read_text(encoding="utf-8")
        targets = set(re.findall(r"\]\(([^)#]+)", guide))
        self.assertTrue(
            {"peer-ports.json", "peer-example.json", "peer-dependencies.json"} <= targets
        )
        for target in targets:
            if not target.startswith("https://"):
                self.assertTrue((ROOT / target).is_file(), target)
        for page in ("README.md", "guides/flow.md", "guides/extensions.md"):
            path = c.ROOT / page
            links = re.findall(r"\]\(([^)#]+)", path.read_text(encoding="utf-8"))
            self.assertIn(ROOT / "peer.md", [(path.parent / x).resolve() for x in links])
        ports = c.read("examples/cooperation/peer-ports.json")
        expected = {
            "local": ("target_prior", "target_candidates"),
            "anchor": ("observer_place", "marker_to_observer"),
            "relative": ("target_relative", "observer_to_target"),
            "witness": ("observer_presence", "observer_in_place"),
            "review": ("support_set", "conditional_only"),
        }
        self.assertEqual(ports.keys(), expected.keys())
        self.assertEqual(len({c._id(p) for p in ports.values()}), len(ports))
        common = set(c.read("profiles/runtime/capability-v1.json")["port"]) - {"schema"}
        for name, port in ports.items():
            self.assertEqual(port.keys(), common | {"meaning"})
            self.assertEqual((port["interface"], port["revision"]), ("peer." + name, "1"))
            self.assertEqual((port["mode"], port["on_loss"]), ("observe", "withhold"))
            self.assertEqual((port["frame"], port["unit"]), ("query", "hypothesis"))
            self.assertEqual((port["result"], port["meaning"]), expected[name])

    def test_same_frame_supports_two_relations_but_routes_do_not_vote(self):
        data = deepcopy(self.sample)
        items = data["deliveries"]
        self.assertEqual(len(items), 4)
        self.assertEqual(len({c._id(d["fact"]) for d in items}), 3)
        self.assertEqual(items[0]["fact"], items[1]["fact"])
        self.assertNotEqual(items[0]["via"], items[1]["via"])
        self.assertEqual(items[0]["fact"]["raw"], items[2]["fact"]["raw"])
        want = dict(
            status="conditional",
            before=["left.B", "right.B"],
            visual=["left.B"],
            after=["left.B"],
            selected="left.B",
        )
        self.assertEqual(review(data), want)
        items.pop(0)
        items.reverse()
        self.assertEqual(review(data), want)
        anchor = items[-1]
        items.extend(dict(anchor, via=f"relay.{n}") for n in range(10))
        self.assertEqual(review(data), want)
        data["deliveries"] = [d for d in items if d["fact"]["predicate"] != "witness"]
        self.assertEqual(self.check_withheld(data), ["left.B"])

    def test_no_hidden_control_or_clearance_fields(self):
        for where, extra in (
            ((), {"op": "commit"}),
            (("question",), {"authority": "pass"}),
            (("deliveries", 0), {"grant": "allow"}),
            (("deliveries", 2, "fact"), {"clear": True}),
            (("deliveries", 3, "fact"), {"exited": True}),
        ):
            with self.subTest(where=where), self.assertRaises(ValueError):
                data = deepcopy(self.sample)
                obj = data
                for k in where:
                    obj = obj[k]
                obj.update(extra)
                review(bind(data))

    def test_identity_and_purpose_are_checked_before_intersection(self):
        for field in ("pin", "alignment", "independence", "frame"):
            with self.subTest(field=field):
                data = deepcopy(self.sample)
                data["question"][field] = "other" if field == "frame" else "d" * 64
                self.check_withheld(data)
        for predicate in ROLES:
            for field in ("provider", "observer", "observed", "applies_to"):
                with self.subTest(predicate=predicate, field=field):
                    data = deepcopy(self.sample)
                    update_facts(data, predicate, **{field: "other"})
                    self.check_withheld(data)
        for field in ("target", "marker", "witness"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                data = deepcopy(self.sample)
                data["question"][field] = data["question"]["observer"]
                review(bind(data))
        data = deepcopy(self.sample)
        providers = data["question"]["providers"]
        providers["witness"] = providers["relative"]
        with self.assertRaises(ValueError):
            review(bind(data))

    def test_independence_cannot_be_inferred_from_distinct_names(self):
        for field in ("alignment", "independence", "roots"):
            data = deepcopy(self.sample)
            data["question"][field] = None
            self.check_withheld(bind(data))
        for field in ("raw", "roots"):
            for source in ("local", 0, 2):
                with self.subTest(field=field, source=source):
                    data = deepcopy(self.sample)
                    items = data["deliveries"]
                    # Give each source a different frame to isolate each intersection.
                    items[2]["fact"]["raw"] = ["4" * 64]
                    prior = data["question"] if source == "local" else items[source]["fact"]
                    witness = items[3]["fact"]
                    witness[field] = sorted({*witness[field], prior[field][-1]})
                    self.assertEqual(self.check_withheld(data), ["left.B"])
        for predicate in ROLES:
            data = deepcopy(self.sample)
            update_facts(data, predicate, roots=None)
            self.check_withheld(data)

    def test_support_is_not_picked_by_position_or_a_majority(self):
        for predicate, support, status in (
            ("anchor", ["bay.right"], "conflict"),
            ("witness", ["bay.right"], "conflict"),
            ("relative", [["bay.right", "right.B"]], "conflict"),
            ("relative", [["bay.left", "other.B"]], "conflict"),
            ("relative", [["bay.left", "left.B"], ["bay.left", "right.B"]], "unknown"),
            ("witness", ["bay.left", "bay.right"], "unknown"),
            ("anchor", ["bay.left", "bay.right"], "unknown"),
            ("anchor", [], "unknown"),
            ("witness", [], "unknown"),
            ("relative", [], "unknown"),
        ):
            with self.subTest(predicate=predicate, support=support):
                data = deepcopy(self.sample)
                update_facts(data, predicate, support=support)
                self.check_withheld(data, status)
        data = deepcopy(self.sample)
        data["question"]["before"] = []
        self.check_withheld(bind(data))
        data = deepcopy(self.sample)
        data["deliveries"][0]["fact"]["latest_ns"] = "91"
        self.check_withheld(data, "conflict")

    def test_relative_visibility_can_cross_bays(self):
        data = deepcopy(self.sample)
        data["deliveries"][2]["fact"]["support"] = [["bay.left", "right.B"]]
        self.assertEqual(
            review(data),
            dict(
                status="conditional",
                before=["left.B", "right.B"],
                visual=["right.B"],
                after=["right.B"],
                selected="right.B",
            ),
        )
        # The same target is still visible, but the observer is no longer unique.
        update_facts(data, "anchor", support=["bay.left", "bay.right"])
        self.assertEqual(self.check_withheld(data), ["right.B"])

    def test_missing_route_preserves_other_evidence_and_conflicts(self):
        for missing in ROLES:
            data = deepcopy(self.sample)
            data["deliveries"] = [
                d for d in data["deliveries"] if d["fact"]["predicate"] != missing
            ]
            self.assertEqual(
                self.check_withheld(data), ["left.B"] if missing == "witness" else None
            )
        data = deepcopy(self.sample)
        update_facts(data, "anchor", support=["bay.right"])
        self.assertEqual(self.check_withheld(data, "conflict"), ["right.B"])
        data["deliveries"].pop(2)
        self.assertIsNone(self.check_withheld(data, "conflict"))

    def test_one_frame_cannot_have_disjoint_sampling_times(self):
        data = deepcopy(self.sample)
        f = data["deliveries"][2]["fact"]
        f.update(sampled_ns="91", latest_ns="92")
        self.assertIsNone(self.check_withheld(data, "conflict"))
        f["raw"].append("4" * 64)
        self.assertIsNone(self.check_withheld(data, "conflict"))
        f["sampled_ns"] = "90"
        self.assertEqual(review(data)["status"], "conditional")
        f.update(sampled_ns="91", raw=["4" * 64])
        self.assertEqual(review(data)["status"], "conditional")

    def test_question_must_be_comparable_before_diagnosing_conflict(self):
        for field, value in (("alignment", None), ("until_ns", "100"), ("at_ns", "101")):
            with self.subTest(field=field):
                data = deepcopy(self.sample)
                data["question"][field] = value
                update_facts(data, "witness", support=["bay.right"])
                self.assertIsNone(self.check_withheld(bind(data)))
                data["deliveries"][0]["fact"]["support"] = ["bay.right"]
                self.assertIsNone(self.check_withheld(data))
        # A lack of independent confirmation blocks selection but preserves disagreement.
        data = deepcopy(self.sample)
        data["question"]["independence"] = None
        update_facts(data, "witness", support=["bay.right"])
        self.assertEqual(self.check_withheld(bind(data), "conflict"), ["left.B"])

    def test_time_is_checked_before_route_deduplication(self):
        for where, key, value in (
            ("question", "from_ns", "89"),
            ("question", "at_ns", "89"),
            ("question", "at_ns", "101"),
            ("question", "until_ns", "100"),
            ("delivery", "received_ns", "89"),
            ("delivery", "received_ns", "101"),
            ("fact", "latest_ns", "87"),
            ("fact", "until_ns", "100"),
        ):
            with self.subTest(where=where, key=key):
                data = deepcopy(self.sample)
                item = data["deliveries"][2 if where == "fact" else 0]
                obj = {"question": data["question"], "delivery": item, "fact": item["fact"]}[
                    where
                ]
                obj[key] = value
                visual = self.check_withheld(bind(data))
                self.assertEqual(visual, ["left.B"] if where == "delivery" else None)
        data = deepcopy(self.sample)
        data["deliveries"][3]["fact"]["until_ns"] = "100"
        self.assertEqual(self.check_withheld(data), ["left.B"])
        data = deepcopy(self.sample)
        data["question"].update(from_ns="88", at_ns="90", until_ns="101")
        for item in data["deliveries"]:
            item["received_ns"] = "90"
            item["fact"]["until_ns"] = "101"
        data["deliveries"][0]["received_ns"] = "100"
        self.assertEqual(review(bind(data))["status"], "conditional")

    def test_only_admissible_facts_can_contradict_another_valid_copy(self):
        for field, value in (
            ("observed", "other"),
            ("until_ns", "100"),
            ("question", "e" * 64),
        ):
            with self.subTest(field=field):
                data = deepcopy(self.sample)
                bad = data["deliveries"][0]["fact"]
                bad.update(support=["bay.right"], **{field: value})
                self.assertEqual(self.check_withheld(data), ["left.B"])
                alternative = deepcopy(data["deliveries"][1])
                alternative["fact"]["support"] = ["bay.right"]
                data["deliveries"].append(alternative)
                self.assertIsNone(self.check_withheld(data, "conflict"))

    def test_strict_field_types_and_set_order(self):
        with self.assertRaises(ValueError):
            c.load(c.dump(self.sample).replace('"via":', '"via":"other","via":', 1))
        for key, value in (
            ("sampled_ns", "088"),
            ("latest_ns", 90),
            ("until_ns", str(2**63)),
            ("provider", "bad token"),
            ("raw", []),
            ("raw", ["A" * 64]),
            ("raw", ["a" * 64] * 2),
            ("roots", []),
            ("roots", ["z", "a"]),
            ("support", ["left.B"]),
            ("support", [["bay.left", "left.B"]] * 2),
            ("support", [["bay.left", "right.B"], ["bay.left", "left.B"]]),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                data = deepcopy(self.sample)
                data["deliveries"][2]["fact"][key] = value
                review(data)
