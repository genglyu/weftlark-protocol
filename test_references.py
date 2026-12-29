"""Keep the informative cross-references tied to named conformance examples, offline."""

import re
import unittest
from pathlib import Path

import conformance


def check_references(bibliography, pages, known):
    anchors = re.findall(r'<a id="([a-z0-9-]+)"></a>', bibliography)
    local = set(re.findall(r"\]\(#([^)]+)\)", bibliography))
    if not anchors or len(set(anchors)) != len(anchors) or set(anchors) != local:
        raise ValueError("Missing or ambiguous bibliography anchor")
    linked = set()
    for path, text in pages.items():
        refs = re.findall(r"\]\(REFERENCES\.md(?:#([^)]+))?\)", text)
        if not refs:
            raise ValueError(f"No bibliography link in {path}")
        linked.update(filter(None, refs))
    if linked != local:
        raise ValueError(f"Unresolved bibliography sections {sorted(linked ^ local)}")
    cited = set(re.findall(r"`([A-Z][0-9]*-[0-9]+)`", bibliography))
    if not cited or cited - known:
        raise ValueError(f"Unresolved case references {sorted(cited - known)}")


class ReferenceTests(unittest.TestCase):
    def test_protocol_and_scope_link_real_examples(self):
        root = Path(__file__).parent
        pages = {f: (root / f).read_text(encoding="utf-8")
                 for f in ("README.md", "SPEC.md", "SCOPE.md")}
        known = {row[0] for suite in (conformance.traces, conformance.scoped_traces)
                 for row in suite()}
        check_references((root / "REFERENCES.md").read_text(encoding="utf-8"), pages, known)

    def test_unknown_case_and_broken_link_are_detected(self):
        source = '<a id="demo"></a> [section](#demo) `T-123`'
        good = {"page": "[details](REFERENCES.md#demo)"}
        check_references(source, good, {"T-123"})
        with self.assertRaisesRegex(ValueError, "T-123"):
            check_references(source, good, set())
        with self.assertRaisesRegex(ValueError, "other"):
            check_references(source, {"page": "[details](REFERENCES.md#other)"}, {"T-123"})
        with self.assertRaisesRegex(ValueError, "anchor"):
            check_references("", good, set())
