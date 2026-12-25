"""Startup regressions shared by the two skill manifests. No host or review required."""
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / "hooks/project_context.py"
sys.path.insert(0, str(HELPER.parent))
VARIANTS = ("SKILL.md", "SKILL.qwen.md")


class Startup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.env = dict(os.environ, CLAUDE_SKILL_DIR=str(ROOT), CODEX="review", AGY="review",
                        DB_ENGINE="postgres", REVIEW_ROUNDS_MAX="9")
        self.env["PATH"] = str(self.root / "bin") + os.pathsep + self.env["PATH"]
        for name in ("find", "grep"):
            self.put("bin/" + name, "#!/bin/sh\nexit 1\n").chmod(0o755)

    def put(self, name, value):
        f = self.root / name
        f.parent.mkdir(exist_ok=True, parents=True)
        f.write_text(value)
        return f

    def detect(self, cwd=None):
        return json.loads(subprocess.check_output([sys.executable, "-B", str(HELPER)],
                          cwd=cwd or self.root, env=self.env, text=True))

    def test_manifest_commands_find_hidden_files_even_when_search_is_filtered(self):
        self.put("app/.n2i-dev-cycle/config", "DB_ENGINE=sqlserver\nMIGRATION_DOC='release plan.md'\n")
        self.put("app/docs/release plan.md", "steps")
        self.put("node_modules/.n2i-dev-cycle/config", "DB_ENGINE=postgres")
        self.put("app/Model.cs", "UseNpgsql()")
        for name in VARIANTS:
            with self.subTest(name=name):
                section = (ROOT / name).read_text().split("## Dynamic Context")[1].split("## Input Parsing")[0]
                line = next((s for s in section.splitlines() if "hooks/project_context.py" in s), "")
                self.assertTrue(line, "No startup command")
                command = line.split(chr(96))[1].replace("<skill-dir>", str(ROOT))
                ctx = json.loads(subprocess.check_output(["sh", "-c", command], cwd=self.root, env=self.env))
                self.assertEqual(ctx["CONFIG"], "app/.n2i-dev-cycle/config")
                self.assertEqual(ctx["MIGRATION_DOCS"], "app/docs/release plan.md")
                self.assertEqual(ctx["DB_ENGINE"], "sqlserver")
                self.assertEqual(ctx["DB_SOURCE"], "config")
                self.assertEqual(ctx["DB_DETECTED"], "postgres")
                self.assertEqual(ctx["CODEX"], "off")
                self.assertEqual(ctx["AGY"], "off")
                self.assertEqual(ctx["REVIEW_ROUNDS_MAX"], "1")

    def test_git_root_wins_from_subdirectory_and_ignores_unrelated_config(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.put(".n2i-dev-cycle/config", 'export DB_ENGINE="sqlserver" # pinned\nFORGE=gitlab\n')
        self.put("client/.n2i-dev-cycle/config", "DB_ENGINE=postgres")
        ctx = self.detect(self.root / "client")
        self.assertEqual(ctx["DB_ENGINE"], "sqlserver")
        self.assertEqual(ctx["FORGE_OVERRIDE"], "gitlab")
        self.assertEqual(ctx["MIGRATION_DOCS"], "none")
        self.assertEqual(ctx["CONFIG"], ".n2i-dev-cycle/config")

    def test_auto_migrator_then_packages_then_confirm_ambiguous(self):
        self.put(".n2i-dev-cycle/config", "DB_ENGINE=auto\n")
        self.put("old/App.cs", "UseNpgsql()")
        self.put("app.csproj", "dbup-postgresql")
        app = self.put("API source/App.cs", ".SqlDatabase(")
        self.assertEqual(self.detect()["DB_ENGINE"], "sqlserver")
        app.unlink()
        self.assertEqual(self.detect()["DB_SOURCE"], "pkg")
        self.put("other.csproj", "EntityFrameworkCore.SqlServer")
        self.assertTrue(self.detect()["DB_CONFIRM"])
        self.assertEqual(self.detect()["DB_SOURCE"], "default")

    def test_ambiguous_documents_and_configs_are_not_guessed(self):
        self.put("a/.n2i-dev-cycle/config", "DB_ENGINE=sqlserver")
        self.put("b/.n2i-dev-cycle/config", "DB_ENGINE=postgres")
        self.assertEqual(self.detect()["CONFIG"], "ambiguous")
        self.put(".n2i-dev-cycle/config", "MIGRATION_DOC=status.md")
        self.put("a/status.md", "")
        self.put("b/status.md", "")
        self.assertEqual(self.detect()["MIGRATION_DOCS"], "ambiguous")
        self.put(".n2i-dev-cycle/config", "MIGRATION_DOC=a/status.md")
        self.assertEqual(self.detect()["MIGRATION_DOCS"], "a/status.md")

    def test_legacy_quotes_commands_and_review_settings_share_one_parser(self):
        self.put(".n2i-dev-cycle/config",
                 '  export CODEX="review"  # approved\nREVIEW_CHECKLIST="checks here.md" # docs\n'
                 'FRONTEND_VALIDATE_CMD=cd "$FRONTEND" && pnpm lint && pnpm test\n'
                 'BACKEND_VALIDATE_CMD=\'dotnet test "${SLN}" -v minimal\'\n'
                 'E2E_CMD=$(touch should-never-run)\n')
        self.put("checks here.md", "### Can ship\n")
        data = json.loads(subprocess.check_output([sys.executable, "-B", str(ROOT / "hooks/cycle.py"),
                                                  "config"], cwd=self.root, env=self.env))
        self.assertEqual(data["BACKEND_VALIDATE_CMD"], 'dotnet test "${SLN}" -v minimal')
        self.assertEqual(data["FRONTEND_VALIDATE_CMD"], 'cd "$FRONTEND" && pnpm lint && pnpm test')
        ctx = self.detect()
        self.assertNotIn("should-never-run", json.dumps(ctx))
        self.assertFalse((self.root / "should-never-run").exists())
        self.assertEqual(ctx["CODEX"], "review")
        gate = runpy.run_path(str(ROOT / "hooks/review-gate.py"))
        self.assertTrue(gate["codex_enabled"](self.root))
        self.assertEqual(gate["checklist_headings"](self.root), ["Can ship"])
        self.put(".n2i-dev-cycle/config", "CODEX=review\nCODEX=off\n")
        self.assertFalse(gate["codex_enabled"](self.root))

    def test_nested_config_consistent_across_cli_and_gate(self):
        self.put("api/.n2i-dev-cycle/config", "REVIEW_CHECKLIST=rules.md\nDB_ENGINE=sqlserver\n")
        self.put("rules.md", "### Check")
        gate = runpy.run_path(str(ROOT / "hooks/review-gate.py"))
        self.assertEqual(gate["checklist_headings"](self.root), ["Check"])
        data = json.loads(subprocess.check_output([sys.executable, "-B", str(ROOT / "hooks/cycle.py"),
                                                  "config"], cwd=self.root))
        self.assertEqual(data["DB_ENGINE"], "sqlserver")

    def test_nested_config_included_in_publication_scan(self):
        from unittest.mock import patch
        self.put("api/.n2i-dev-cycle/config", "token = " + repr("x9" * 12))
        scan = runpy.run_path(str(ROOT / "hooks/pre-push-secret-scan.py"))["check"]
        with patch.dict(scan.__globals__, {"outgoing": lambda *args: ""}):
            self.assertTrue(scan(self.root))

    def test_workarounds_and_freeze_apply_to_both_manifests(self):
        for name in VARIANTS:
            with self.subTest(name=name):
                text = " ".join((ROOT / name).read_text().split())
                for needle in ("across tool calls", "rtk proxy", "quietest", "MIGRATION_DOCS",
                               "one independent verification", "starting session model", "review budget"):
                    self.assertTrue(needle in text, name + " missing " + needle)
        loop = " ".join((ROOT / "references/build-loop.md").read_text().split())
        for needle in ("-v minimal", "--watch=false", "quietest", "failure count", "$FRONTEND", "argv"):
            self.assertTrue(needle in loop, "validation fallback missing " + needle)
