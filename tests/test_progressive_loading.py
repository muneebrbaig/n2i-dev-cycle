"""Guard the active entry point and phase-specific reference routing."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = (ROOT / "SKILL.md").read_text()
REFS = ROOT / "references"


def sections(doc):
    """Ignore headings in example templates and fenced code."""
    text = re.sub(r"^```.*?^```[ \t]*$", "", doc, flags=re.S | re.M)
    return re.findall(r"^## (.+)$", text, re.M)


def route_table():
    return {cells[0]: set(re.findall(r"references/([\w-]+\.md)", cells[1]))
            for line in SKILL.splitlines() if line.startswith("| ")
            for cells in [[cell.strip() for cell in line.strip("|").split("|")]]
            if len(cells) >= 2}


class ProgressiveLoading(unittest.TestCase):
    def test_entry_budget(self):
        self.assertLessEqual(len(SKILL.splitlines()), 150)
        # Offline proxy, deliberately charge long words and punctuation separately.
        estimate = re.findall(r"[a-zA-Z]{1,5}|[0-9]{1,3}|[^a-zA-Z0-9\s]|\n", SKILL)
        self.assertLessEqual(len(estimate), 5000)
        self.assertLessEqual(len(SKILL.encode()), 15000)

    def test_long_pages_have_complete_indexes(self):
        for path in (ROOT / "SKILL.md", *REFS.glob("*.md")):
            doc = path.read_text()
            if len(doc.splitlines()) <= 100:
                continue
            with self.subTest(file=path.name):
                self.assertIn("## Contents", doc[:1000], path.name)
                toc = doc.split("## Contents", 1)[1].split("\n## ", 1)[0]
                listed = re.findall(r"^- (.+)$", toc, re.M)
                self.assertEqual([h for h in sections(doc) if h != "Contents" and h not in listed], [])

    def test_phase_routes_are_selective(self):
        routes = route_table()
        expected = {
            "1": {"intake.md", "brainstorming.md"},
            "2": {"branch.md"},
            "3": {"planning.md"},
            "4": {"build-loop.md", "tdd.md"},
            "5": {"build-loop.md", "verification.md", "diff-review.md"},
            "6": {"build-loop.md"},
            "7": {"debugging.md", "ledger.md", "tdd.md"},
            "8": {"finishing.md"},
            "9": {"improve.md"},
        }
        for phase, targets in expected.items():
            with self.subTest(phase=phase):
                self.assertEqual(routes.get(phase), targets)
        self.assertIn("only when", SKILL.lower())

    def test_specialized_guidance_is_directly_reachable(self):
        routes = route_table()
        for trigger, name in (("Delegation", "execution"), ("Model choice", "models"),
                              ("Checkpoint or resume", "ledger"), ("Review or validation", "review-budget"),
                              ("Findings", "findings"), ("Memory", "memory"),
                              ("High-risk plan", "doubt"), ("Code review", "prepush-prompt"),
                              ("External Codex", "codex"), ("External AGY", "agy")):
            with self.subTest(trigger=trigger):
                self.assertEqual(routes.get(trigger), {name + ".md"})

    def test_local_references_resolve_including_bare_names_and_anchors(self):
        docs = [ROOT / "SKILL.md", ROOT / "README.md", *REFS.glob("*.md"), *ROOT.glob("agents/*.md")]
        for path in docs:
            for ref, anchor in re.findall(r"(?:references/|(?<=`))([a-z-]+\.md)(#[a-z0-9-]+)?(?=[` )])",
                                          path.read_text()):
                if "/" not in ref and f"references/{ref}" not in path.read_text() and path.parent != REFS:
                    continue
                if ref in {"notes.md", "progress.md", "instincts.md", "claude.md"}:
                    continue
                with self.subTest(source=path.name, target=ref):
                    self.assertTrue((REFS / ref).is_file(), ref)
                    if anchor:
                        headings = re.findall(r"^#{1,4} (.*)$", (REFS / ref).read_text(), re.M)
                        self.assertIn(anchor[1:], [h.lower().replace(" ", "-") for h in headings])

    def test_policies_have_one_home_and_legacy_routes_still_resolve(self):
        index = (REFS / "execution.md").read_text()
        for name, marker in (("models", "| `n2i-doubter` |"), ("ledger", "## Checkpoint Ledger"),
                             ("review-budget", "## Shared review budget"), ("findings", "## Review findings"),
                             ("memory", "## Memory Integration")):
            with self.subTest(name=name):
                self.assertIn(f"references/{name}.md", index)
                homes = [p.name for p in REFS.glob("*.md") if marker in p.read_text()]
                self.assertEqual(homes, [name + ".md"])
        self.assertNotIn("## General Development Standards", SKILL)
        self.assertEqual(SKILL.count("**Review freeze.**"), 1)
        self.assertNotIn("Freeze one consolidated batch before edits", (REFS / "build-loop.md").read_text())

    def test_startup_and_stop_controls_remain_in_the_entry_point(self):
        self.assertEqual(len(re.findall(r"^- .+?: !`", SKILL, re.M)), 8)
        for marker in ("rtk proxy", "across tool calls", "MIGRATION_DOCS", "REVIEW_CHECKLIST",
                       "Phase 3: plan approved", "RED", "GREEN", "quietest", "secret scan",
                       "one independent verification", "Spare rounds grant no permission",
                       "cycle.py ready", "explicit publication", "even when no lessons"):
            self.assertIn(marker, SKILL, marker)
