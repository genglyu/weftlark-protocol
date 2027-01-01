"""Check public paths, topic ownership and unittest discovery without a Git checkout."""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from . import conformance as c

if "." in __package__:
    from .. import reference as ref
else:
    import reference as ref

ROOT = c.ROOT
FILES = {
    ".gitignore", "AGENTS.md", "CONTRIBUTING.md", "FORMAL.md", "LICENSE",
    "README.md", "ROADMAP.md", "SPEC.md", "VERSION", "conformance.py",
    "llms.txt", "reference.py",
}
DIRECTORIES = {".github", "base", "checks", "examples", "formal", "guides",
               "profiles", "reference", "research"}


def check_modules(checks):
    """Find misplaced tests even in directories unittest would silently skip."""
    expected = set()
    for script in checks.rglob("*.py"):
        if script.parent != checks:
            raise ValueError(f"place Python checks directly in checks/: {script}")
        if script.name in ("__init__.py", "collective_vectors.py"):
            continue
        if not re.fullmatch(r"test_[a-z][a-z0-9]*(?:_[a-z0-9]+)*\.py", script.name):
            raise ValueError(f"invalid check name: {script}")
        expected.add(script.stem)
    return expected


def discovered_modules(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from discovered_modules(item)
        else:
            yield type(item).__module__.split(".")[-1]


class LayoutTests(unittest.TestCase):
    def test_public_root_and_test_discovery(self):
        for f in FILES:
            self.assertTrue((ROOT / f).is_file(), f)
        # Private dot directories and Python caches are outside the public tree.
        for item in ROOT.iterdir():
            if item.name.startswith(".") or item.name == "__pycache__":
                continue
            self.assertIn(item.name, DIRECTORIES if item.is_dir() else FILES)
        checks = ROOT / "checks"
        self.assertTrue((checks / "__init__.py").is_file())
        expected = check_modules(checks)
        loader = unittest.TestLoader()
        suite = loader.discover(str(ROOT))
        self.assertFalse(loader.errors, loader.errors)
        self.assertEqual(set(discovered_modules(suite)), expected)

    def test_unimported_subdirectory_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            checks = Path(tmp)
            (checks / "test_visible.py").touch()
            self.assertEqual(check_modules(checks), {"test_visible"})
            (checks / "extra").mkdir()
            (checks / "extra/test_skipped.py").touch()
            with self.assertRaisesRegex(ValueError, "test_skipped"):
                check_modules(checks)

    def test_check_names_have_no_empty_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            checks = Path(tmp)
            for name in ("test_use__v2.py", "test_use_.py", "test_Use2.py"):
                with self.subTest(name=name):
                    (checks / name).touch()
                    with self.assertRaisesRegex(ValueError, "invalid check name"):
                        check_modules(checks)
                    (checks / name).unlink()

    def test_sections_link_to_every_topic_and_material(self):
        entries = ref.topics()["topics"]
        home = set(ref.local_links(ROOT / "README.md"))
        indexes = {folder: ROOT / folder / "README.md" for folder in ref.SECTIONS}
        self.assertTrue(set(indexes.values()) <= home)
        links = {folder: set(ref.local_links(index)) for folder, index in indexes.items()}
        for key, info in entries.items():
            with self.subTest(topic=key):
                page = ROOT / info["document"]
                self.assertIn(page, home if page.parent == ROOT else links[page.relative_to(ROOT).parts[0]])
                if info["kind"] == "profile":
                    self.assertTrue(info["checks"], "missing independent check")
                for path in info["checks"] + info["assets"]:
                    self.assertTrue((ROOT / path).is_file(), path)
                self.assertTrue(set(info["related"]) <= entries.keys())
        for folder in ref.SECTIONS:
            for page in (ROOT / folder).rglob("*"):
                if page.is_file() and "__pycache__" not in page.parts:
                    self.assertIn(page.suffix, (".md", ".json"), page)

    def test_profile_names_match_declared_versions(self):
        for key, info in ref.topics()["topics"].items():
            if info["kind"] != "profile":
                continue
            with self.subTest(profile=key):
                name, version = key.rsplit("-v", 1)
                suffix = name.replace("-", " ") + " " + version
                self.assertTrue(info["title"].lower().endswith(" " + suffix))
                fields = Path(info["document"]).with_suffix(".json")
                if not (ROOT / fields).is_file():
                    continue  # Some profiles define records only in prose and tests.
                record = c.read(fields)
                if name == "use":
                    record = record["intent"]
                elif name == "membership":
                    record = record["scope"]
                field = name.replace("-", "_")
                self.assertEqual(record.get(field, record.get("version")), version)

    def test_repository_links_resolve_locally(self):
        pages = [ROOT / name for name in FILES if name.endswith((".md", ".txt"))]
        for folder in DIRECTORIES:
            pages.extend((ROOT / folder).rglob("*.md"))
        for page in pages:
            for path in ref.local_links(page):
                self.assertTrue(path.is_relative_to(ROOT) and path.exists(), (page, path))

    def test_topic_lookup_is_stable_and_read_only(self):
        def query(*args):
            return subprocess.run([sys.executable, "-IBS", str(ROOT / "reference.py"), *args],
                                  capture_output=True, check=False)

        index = query("--topics")
        self.assertEqual(index.returncode, 0, index.stderr)
        self.assertEqual(index.stdout, (ROOT / "reference/topics.json").read_bytes())
        item = c.load(query("--topic", "use-v2").stdout)
        self.assertEqual(item, {"id": "use-v2", **c.load(index.stdout)["topics"]["use-v2"]})
        self.assertEqual(item["document"], "profiles/execution/use-v2.md")
        self.assertIn("profiles/execution/use-v2-cases.json", item["assets"])
        self.assertIn("use-v1", item["related"])
        for key in ("Use-v2", "", "../SPEC.md"):
            response = query("--topic", key)
            self.assertEqual(response.returncode, 2)
            self.assertEqual(response.stdout, b"")

    def test_invalid_or_ambiguous_topics_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("SPEC.md", "FORMAL.md"):
                shutil.copyfile(ROOT / name, root / name)
            for name in ("profiles/runtime", "examples/learning", "guides"):
                (root / name).mkdir(parents=True)
            (root / "guides/demo.md").write_text("# Demo\n", encoding="utf-8")
            for path, error in (
                ("guides/Bad_name.md", "invalid topic path"),
                ("examples/learning/demo.md", "duplicate topic"),
                ("profiles/runtime/clock.md", "invalid topic version"),
                ("profiles/runtime/clock-v01.md", "invalid topic version"),
                ("examples/learning/clock-v2.md", "invalid topic version"),
                ("guides/orphan.json", "expected one topic"),
            ):
                with self.subTest(path=path):
                    (root / path).write_text("# Example\n", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, error):
                        ref.topics(root)
                    (root / path).unlink()
            (root / "guides/demo-case.md").write_text("# Case\n", encoding="utf-8")
            (root / "guides/demo-case.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "expected one topic"):
                ref.topics(root)
