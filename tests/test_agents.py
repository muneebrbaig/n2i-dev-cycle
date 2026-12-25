import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTS = sorted((ROOT / "agents").glob("n2i-*.md"))
MODELS = {
    "n2i-ci-triage": "sonnet",
    "n2i-diff-scanner": "haiku",
    "n2i-unit-runner": "haiku",
    "n2i-e2e-runner": "haiku",
    "n2i-doubter": "opus",
    "n2i-prepush-reviewer": "opus",
}
READ_ONLY = {"n2i-prepush-reviewer", "n2i-ci-triage", "n2i-e2e-runner", "n2i-unit-runner", "n2i-diff-scanner", "n2i-doubter"}
WRITE_TOOLS = {"Edit", "Write", "NotebookEdit"}
SIBLING_SKILLS = ("n2i-dev-cycle", "n2i-sec-audit")  # skill names, not agent names


def frontmatter(path):
    m = re.match(r"---\n(.*?)\n---\n", path.read_text(), re.S)
    assert m, f"{path.name}: no frontmatter"
    return dict(line.split(": ", 1) for line in m.group(1).splitlines())


class AgentFiles(unittest.TestCase):
    def test_expected_agents_exist(self):
        self.assertEqual({p.stem for p in AGENTS}, READ_ONLY)

    def test_frontmatter_valid(self):
        for p in AGENTS:
            fm = frontmatter(p)
            with self.subTest(agent=p.stem):
                self.assertEqual(fm["name"], p.stem)
                self.assertEqual(fm["model"], MODELS[p.stem])
                self.assertTrue(fm["description"].strip())
                self.assertTrue(fm["tools"].strip())

    def test_claude_tiers_are_distinct_from_session_and_portable_roles(self):
        routing = (ROOT / "references/models.md").read_text()
        for agent, tier in MODELS.items():
            self.assertIn(f"| `{agent}` | `{tier}` |", routing)
        for name in ("SKILL.md", "SKILL.qwen.md"):
            text = " ".join((ROOT / name).read_text().split())
            self.assertIn("main session", text)
            self.assertIn("role-specific", text)
            self.assertNotIn("agents that can inherit it", text)
        self.assertIn("model: sonnet", routing)
        self.assertIn("same reservation", routing)

    def test_models_follow_role_across_hosts_without_multi_model_frontmatter(self):
        routing = (ROOT / "references/models.md").read_text()
        for pair in ("opus` | Astra", "sonnet` | Sol", "haiku` | Luna"):
            self.assertIn(pair, routing)
        self.assertIn("exact model ID", routing)
        for p in AGENTS:
            self.assertNotIn(",", frontmatter(p)["model"])

    def test_no_agent_can_edit_files(self):
        for p in AGENTS:
            tools = {t.strip() for t in frontmatter(p)["tools"].split(",")}
            with self.subTest(agent=p.stem):
                self.assertFalse(tools & WRITE_TOOLS)

    def test_no_agent_can_invoke_nested_skills(self):
        for p in AGENTS:
            tools = {t.strip() for t in frontmatter(p)["tools"].split(",")}
            with self.subTest(agent=p.stem):
                self.assertNotIn("Skill", tools)

    def test_agents_are_referenced_in_docs(self):
        docs = {
            "models": (ROOT / "references/models.md").read_text(),
            "readme": (ROOT / "README.md").read_text(),
        }
        for p in AGENTS:
            for name, text in docs.items():
                with self.subTest(agent=p.stem, doc=name):
                    self.assertIn(p.stem, text)

    def test_every_agent_token_in_docs_is_a_real_agent(self):
        names = {p.stem for p in AGENTS}
        docs = [ROOT / "SKILL.md", ROOT / "SKILL.qwen.md", ROOT / "README.md", *(ROOT / "references").glob("*.md")]
        for doc in docs:
            for tok in re.findall(r"(?<![.\w-])n2i-[a-z0-9-]+", doc.read_text()):
                if tok.startswith(SIBLING_SKILLS):
                    continue
                with self.subTest(doc=doc.name, token=tok):
                    self.assertIn(tok, names)


    def test_contents_lists_match_headings(self):
        for doc in [ROOT / "SKILL.md", ROOT / "SKILL.qwen.md", *(ROOT / "references").glob("*.md")]:
            lines = doc.read_text().split("\n")
            if "## Contents" not in lines:
                continue
            start = lines.index("## Contents") + 1
            listed, i = [], start
            while i < len(lines) and not lines[i].startswith(("---", "## ")):
                if lines[i].lstrip().startswith("- "):
                    listed.append(lines[i].strip()[2:])
                i += 1
            fence, heads = False, []
            for l in lines[i:]:
                if l.startswith("```"):
                    fence = not fence
                if not fence and re.match(r"#{2,3} ", l):
                    heads.append(l.lstrip("#").strip())
            with self.subTest(doc=doc.name):
                self.assertTrue(listed)
                for item in listed:
                    self.assertIn(item, heads)

    def test_named_agent_table_includes_each_role(self):
        text = (ROOT / "references/models.md").read_text()
        for p in AGENTS:
            self.assertIn(f"| `{p.stem}` |", text)


if __name__ == "__main__":
    unittest.main()
