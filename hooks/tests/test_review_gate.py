"""Tests for hooks/review-gate.py. Run: python3 -m unittest discover hooks/tests"""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "review-gate.py"
sys.path.insert(0, str(HOOK.parent))
TEMPLATE = Path(__file__).resolve().parents[2] / "references" / "prepush-prompt.md"
FULL_PROMPT = "Review the diff.\n" + TEMPLATE.read_text().split("## Standing checks", 1)[1]


def user(text):
    return {"type": "user", "message": {"content": text}}


def tool(name, **inp):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}}


def result():
    return {"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}}


class ReviewGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        (root / "repo" / ".n2i-dev-cycle").mkdir(parents=True)
        (root / "repo" / ".n2i-dev-cycle" / "progress.md").write_text("# t\n")
        (root / "plain").mkdir()
        self.repo_file = str(root / "repo" / "a.py")
        self.plain_file = str(root / "plain" / "a.py")

    def run_hook(self, events, active=False):
        transcript = Path(self.tmp.name) / "t.jsonl"
        transcript.write_text("\n".join(json.dumps(e) for e in events))
        out = subprocess.run(
            [sys.executable, str(HOOK)],
            input=json.dumps({"transcript_path": str(transcript), "stop_hook_active": active,
                              "cwd": str(Path(self.repo_file).parent)}),
            capture_output=True, text=True, check=True,
        ).stdout
        return json.loads(out) if out.strip() else None

    def review(self, prompt=FULL_PROMPT):
        return tool("Agent", subagent_type="n2i-prepush-reviewer", prompt=prompt)

    def turn(self, *steps):
        events = [user("/n2i-dev-cycle fix it")]
        for step in steps:
            events += [step, result()]
        return events

    def check_ledger(self, text, *options):
        ledger = Path(self.tmp.name) / "repo" / ".n2i-dev-cycle" / "progress.md"
        ledger.write_text(text)
        return subprocess.run([sys.executable, str(HOOK), "--check-findings", str(ledger), *options],
                              input="{}", capture_output=True, text=True, check=False)

    def retention_report(self):
        state = Path(self.repo_file).parent / ".n2i-dev-cycle"
        result = subprocess.run([sys.executable, str(HOOK), "--retention-report", str(state)],
                                input="{}", capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    def full_review(self, ledger, basis, scope="Parcel-2"):
        path = Path(self.repo_file).parent / ".n2i-dev-cycle" / "progress.md"
        path.write_text(ledger)
        result = subprocess.run([sys.executable, str(HOOK), "--check-full-review", str(path), scope, basis],
                                input="{}", capture_output=True, text=True, check=False)
        self.assertEqual(path.read_text(), ledger)
        return result

    def test_even_a_verified_material_fix_needs_approval_for_another_blind_read(self):
        ledger = "Review IDs | none\n"
        first = self.full_review(ledger, "initial")
        self.assertEqual(first.stdout, "Full review | Parcel-2 | initial\n")
        ledger += first.stdout + self.REQUIRED
        reason = "material fix F01: changes storage selection"
        for basis in ("initial", "push", "tests only", "material fix F01", reason):
            with self.subTest(basis=basis):
                self.assertNotEqual(self.full_review(ledger, basis).returncode, 0)
        fixed = "Finding F01 | fixed | red to green | verified by Codex @ abc123\n"
        self.assertNotEqual(self.full_review(self.REQUIRED + fixed + first.stdout, reason).returncode, 0)
        ledger += fixed + "Review IDs | F02\nFinding F02 | open | Nit | spelling\n"
        self.assertIn("approval", self.full_review(ledger, reason).stderr)
        second = self.full_review(ledger, "user approved turn 4")
        self.assertEqual(second.stdout, "Full review | Parcel-2 | user approved turn 4\n")
        self.assertEqual(self.check_ledger(ledger + second.stdout).returncode, 0)

    def test_push_resume_and_another_material_fix_do_not_reset_full_reviews(self):
        ledger = """Full review | Parcel-2 | initial
Phase 7: resumed
Review IDs | F01
Finding F01 | open | Required | wrong bucket
Finding F01 | fixed | red to green | verified by Codex @ abc123
Full review | Parcel-2 | material fix F01: changes storage selection
Phase 8: pushed
Review IDs | F02
Finding F02 | open | Required | error mapping
Finding F02 | fixed | red to green | verified by Opus @ def456
"""
        self.assertEqual(self.check_ledger(ledger).returncode, 0)
        for basis in ("initial", "material fix F02: changes retry behavior", "user approved", "fix round"):
            with self.subTest(basis=basis):
                self.assertIn("approval", self.full_review(ledger, basis).stderr)
                self.assertIn("approval", self.check_ledger(ledger + f"Full review | Parcel-2 | {basis}\n").stderr)
        third = self.full_review(ledger, "user approved turn 8")
        self.assertEqual(third.stdout, "Full review | Parcel-2 | user approved turn 8\n")
        ledger += third.stdout
        self.assertEqual(self.check_ledger(ledger).returncode, 0)
        self.assertNotEqual(self.full_review(ledger, "user approved turn 8").returncode, 0)
        self.assertEqual(self.full_review(ledger, "user approved turn 9").returncode, 0)
        self.assertEqual(self.full_review(ledger, "initial", "Parcel-3").returncode, 0)

    def test_legacy_local_and_published_reads_share_the_limit(self):
        ledger = """Phase 5: independent read (codex, 1 Required)
Review IDs | F01
Finding F01 | open | Required | wrong store
Finding F01 | fixed | red to green | verified by Codex @ abc123
Phase 8: blind read of published PR at def456
Full review | Parcel-2 | prior line 1
"""
        self.assertIn("approval", self.full_review(ledger, "material fix F01: selection").stderr)
        self.assertNotEqual(self.full_review(ledger, "prior line 5").returncode, 0)
        ledger += "Full review | Parcel-2 | prior line 5\n"
        self.assertIn("approval", self.full_review(ledger, "initial").stderr)
        self.assertEqual(self.full_review(ledger, "user approved turn 11").returncode, 0)

    def test_full_review_rejects_invalid_entries_and_reopened_fixes(self):
        ledger = "Full review | scope | initial\n" + self.REQUIRED
        ledger += "Finding F01 | fixed | red to green | verified by Codex @ abc123\n"
        for entry in ("Full review | scope", "Full review | scope | prior line 99", "Full review | | initial"):
            self.assertNotEqual(self.check_ledger(ledger + entry).returncode, 0)
        for scope in ("", "a|b", "a\nb"):
            self.assertNotEqual(self.full_review(ledger, "initial", scope).returncode, 0)
        ledger += "Finding F01 | open | Required | reopened\n"
        self.assertNotEqual(self.full_review(ledger, "material fix F01: timeout", "scope").returncode, 0)

    def test_only_closed_archives_older_than_90_days_are_proposed(self):
        state = Path(self.repo_file).parent / ".n2i-dev-cycle"
        archive = state / "archive"
        archive.mkdir()
        old = datetime.now(timezone.utc).astimezone().date() - timedelta(days=91)
        boundary = old + timedelta(days=1)
        end = f"Phase 9: completed {old} | no new lessons\n"
        clean = "Review IDs | none\n" + end
        finding = "Review IDs | F01\nFinding F01 | open | Optional | example\n"
        cases = {
            "eligible": clean,
            "fixed": finding + "Finding F01 | fixed | red to green | verified by Opus @ abc123\n" + end,
            "malformed": "Review IDs | none\nFinding F01\n" + end,
            "boundary": clean.replace(str(old), str(boundary)),
            "active": "Review IDs | none\n",
            "legacy": end,
            "bad-date": clean.replace(str(old), "2026-02-31"),
            "missing": "Review IDs | F01\n" + end,
            "open": finding + end,
            "reopened": clean + finding,
            "deferred": finding + "Finding F01 | deferred | ticket #2 | user approved in turn 5\n" + end,
        }
        for name, text in cases.items():
            (archive / f"progress.{name}.md").write_text(text)
        (state / "progress.md").write_text(clean)
        (archive / "progress.link.md").symlink_to(state / "progress.md")
        (archive / "other.md").write_text(clean)
        before = {p: p.read_bytes() for p in state.rglob("*") if p.is_file()}
        self.assertEqual(self.retention_report()["cleanup_candidates"], [
            "progress.eligible.md", "progress.fixed.md",
        ])
        self.assertEqual(before, {p: p.read_bytes() for p in state.rglob("*") if p.is_file()})

    def test_lesson_consolidation_starts_above_50_and_does_not_edit_lessons(self):
        state = Path(self.repo_file).parent / ".n2i-dev-cycle"
        lessons = state / "instincts.md"
        self.assertEqual(self.retention_report()["lesson_count"], 0)
        for count in (50, 51):
            body = "# Instincts\n" + "## A rule\n- Seen: #3\n" * count
            lessons.write_text(body)
            report = self.retention_report()
            self.assertEqual(report["lesson_count"], count)
            self.assertEqual(report["consolidation_due"], count > 50)
            self.assertEqual(lessons.read_text(), body)

    def test_closure_requires_an_inventory_even_after_a_clean_round(self):
        for text in ("Phase 5: review run (0 Critical/Required fixed)",
                     "Review IDs | F01 F02\nReview IDs | none",
                     "Review IDs | none\nFinding F03 | open | Nit | tracing"):
            with self.subTest(text=text):
                self.assertNotEqual(self.check_ledger(text).returncode, 0)
        self.assertEqual(self.check_ledger("Review IDs | none").returncode, 0)

    def test_each_disposition_needs_evidence_and_a_fix_needs_a_reviewer(self):
        start = "Review IDs | F01\nFinding F01 | open | Nit | tracing changes the result\n"
        for status in ("fixed | suite passed", "fixed | red to green | verified by self @ v2",
                       "fixed | red to green | verified by Author @ abc123",
                       "accepted | plan approved | parity loss", "deferred | later | user agreed",
                       "rejected | no bug | ", "decided | low risk | no change"):
            with self.subTest(status=status):
                result = self.check_ledger(start + "Finding F01 | " + status)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("F01", result.stderr)
        for status in ("fixed | tracing red to green | verified by Opus @ abc123",
                       "rejected | wrong branch | api.py:41 returns 404",
                       "accepted | user approved in turn 8 | labels may wrap",
                       "deferred | ticket #123 | user approved in turn 9"):
            with self.subTest(status=status):
                self.assertEqual(self.check_ledger(start + "Finding F01 | " + status).returncode, 0)

    REQUIRED = "Review IDs | F01\nFinding F01 | open | Required | slow on the real host\n"
    DEFERRED = REQUIRED + ("Finding F01 | deferred | ticket #842, due development: no host access yet"
                           " | user approved F01 in turn 9\n")

    def test_a_required_finding_can_wait_with_a_due_point_reason_and_approval_by_id(self):
        result = self.check_ledger(self.DEFERRED)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("F01 (ticket #842, due development): no host access yet", result.stdout)
        for status in ("deferred | ticket #842 | user approved F01 in turn 9",
                       "deferred | ticket #842, due development | user approved F01 in turn 9",
                       "deferred | ticket #842, due development: | user approved F01 in turn 9",
                       "deferred | ticket #842, due : no access | user approved F01 in turn 9",
                       "deferred | due development: no access | user approved F01 in turn 9",
                       "deferred | ticket #842, due development: no access | user approved in turn 9",
                       "deferred | ticket #842, due development: no access | user approved F011 in turn 9",
                       "deferred | ticket #842, due development: no access | user approved F01",
                       "deferred | ticket #842, due development: no access | user approved all 22"):
            with self.subTest(status=status):
                result = self.check_ledger(self.REQUIRED + "Finding F01 | " + status)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("F01", result.stderr)

    def test_a_required_finding_can_be_accepted_only_by_id(self):
        accepted = "Finding F01 | accepted | user approved{} in turn 9 | one sample reads 0"
        self.assertEqual(self.check_ledger(self.REQUIRED + accepted.format(" F01")).returncode, 0)
        for name in ("", " F011", " all 22"):
            with self.subTest(name=name):
                self.assertNotEqual(self.check_ledger(self.REQUIRED + accepted.format(name)).returncode, 0)

    def test_every_acceptance_names_its_decision(self):
        for severity, approval in (("Required", "user approved F01"), ("Nit", "user approved")):
            with self.subTest(severity=severity):
                ledger = self.REQUIRED.replace("Required", severity)
                result = self.check_ledger(ledger + f"Finding F01 | accepted | {approval} | labels wrap")
                self.assertNotEqual(result.returncode, 0)

    def test_a_critical_finding_can_never_wait_or_be_accepted(self):
        critical = self.REQUIRED.replace("Required", "Critical")
        downgraded = critical + "Finding F01 | open | Required | less bad than it looked\n"
        for ledger in (critical, downgraded):
            for status in ("deferred | ticket #842, due development: no access | user approved F01 in turn 9",
                           "accepted | user approved F01 in turn 9 | rows lost"):
                with self.subTest(status=status, ledger=ledger):
                    result = self.check_ledger(ledger + "Finding F01 | " + status)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("F01 is Critical", result.stderr)

    def test_a_deferred_required_finding_blocks_at_its_due_point(self):
        result = self.check_ledger(self.DEFERRED, "--due", "Development")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("F01", result.stderr)
        self.assertEqual(self.check_ledger(self.DEFERRED, "--due", "Part7").returncode, 0)
        fixed = self.DEFERRED + ("Finding F01 | open | Required | due now\n"
                                 "Finding F01 | fixed | 9 s to 1 s | verified by Codex @ abc123\n")
        result = self.check_ledger(fixed, "--due", "development")
        self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_a_ticket_cannot_close_over_its_own_deferred_required_findings(self):
        self.assertIn("F01", self.check_ledger(self.DEFERRED, "--closing", "#842").stderr)
        self.assertEqual(self.check_ledger(self.DEFERRED, "--closing", "#2").returncode, 0)
        minor = "Review IDs | F01\nFinding F01 | open | Nit | x\n"
        minor += "Finding F01 | deferred | ticket #842 | user approved in turn 9\n"
        self.assertEqual(self.check_ledger(minor, "--closing", "#842").returncode, 0)

    def test_every_due_point_counts_and_its_spelling_may_vary(self):
        ledger = self.DEFERRED.replace("due development", "due Part7")
        for options in (("--due", "Part7", "--due", "development"), ("--due", "development", "--due", "Part7"),
                        ("--due", "due Part7"), ("--due", "part-7"), ("--closing", "842"), ("--closing", "org/repo#842"),
                        ("--closing", "https://github.com/org/repo/issues/842"), ("--closing", "#7", "--closing", "#842")):
            with self.subTest(options=options):
                self.assertIn("F01", self.check_ledger(ledger, *options).stderr)
        for options in (("--due", "Part70"), ("--due", "Unit7"), ("--closing", "#1842")):
            with self.subTest(options=options):
                result = self.check_ledger(ledger, *options)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("F01", result.stdout)

    def test_a_deferral_still_blocks_after_its_ledger_is_archived(self):
        archive = Path(self.repo_file).parent / ".n2i-dev-cycle" / "archive"
        archive.mkdir()
        old = archive / "progress.10.md"
        old.write_text("legacy free text\n" + self.DEFERRED + "Phase 9: completed 2026-12-01 | no lessons\n")
        clean = "Review IDs | none\n"
        result = self.check_ledger(clean)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("F01 in archive/progress.10.md", result.stdout)
        for options in (("--due", "development"), ("--closing", "#842")):
            with self.subTest(options=options):
                self.assertIn("F01 in archive/progress.10.md", self.check_ledger(clean, *options).stderr)
        old.write_text(old.read_text() + "Finding F01 | open | Required | due now\n"
                       "Finding F01 | fixed | 9 s to 1 s | verified by Codex @ abc123\n")
        result = self.check_ledger(clean, "--due", "development")
        self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_an_archived_deferral_is_cleared_only_by_a_valid_disposition(self):
        archive = Path(self.repo_file).parent / ".n2i-dev-cycle" / "archive"
        archive.mkdir()
        old = archive / "progress.10.md"
        reopened = self.DEFERRED + "Finding F01 | open | Required | due now\n"
        for text in (reopened, reopened + "Finding F01 | fixed | a | verified by self @ 1\n",
                     self.DEFERRED + "Finding F01 | whatever | a | b\n",
                     self.DEFERRED.replace(", due development:", " later"), self.DEFERRED + "\udcff"):
            with self.subTest(text=text):
                old.write_bytes(text.encode("utf-8", "surrogateescape"))
                self.assertIn("archive/progress.10.md", self.check_ledger("Review IDs | none\n").stderr)
        old.write_text("Finding F01 was fixed, legacy notes\nFinding F02 | odd line\n")
        self.assertEqual(self.check_ledger("Review IDs | none\n").returncode, 0)

    def test_a_handover_names_the_archive_of_an_archived_deferral(self):
        archive = Path(self.repo_file).parent / ".n2i-dev-cycle" / "archive"
        archive.mkdir()
        (archive / "progress.10.md").write_text(self.DEFERRED)
        self.check_ledger("Review IDs | none\n")
        for text, allowed in (("Review: F01 fixed", False), ("Review: clean. Deferred: F01 in progress.10.md", True)):
            with self.subTest(text=text):
                events = self.turn(tool("Bash", command="ls")) + [
                    {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}]
                self.assertEqual(self.run_hook(events) is None, allowed)
        (archive / "progress.10.md").write_text(self.DEFERRED + "Finding F01 | open | Required | due now\n")
        self.assertIn("archive/progress.10.md: Missing or unresolved", self.run_hook(events)["reason"])

    def test_a_handover_must_name_every_deferred_required_finding(self):
        self.check_ledger(self.DEFERRED)
        def handover(text):
            return self.turn(tool("Bash", command="ls")) + [
                {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}]
        self.assertIn("F01", self.run_hook(handover("Review: all clean, see F011"))["reason"])
        self.assertIsNone(self.run_hook(handover("Review: clean. Deferred: F01, due development")))

    def test_an_unknown_option_is_refused_instead_of_ignored(self):
        for options in (("--due",), ("--dew", "development"), ("--due", " ")):
            with self.subTest(options=options):
                self.assertIn("Usage:", self.check_ledger(self.DEFERRED, *options).stderr)

    def test_reopened_blocker_survives_downgrade_and_later_clean_round(self):
        ledger = """Review IDs | F01
Finding F01 | open | Required | lost rows
Finding F01 | fixed | sample test red to green | verified by Codex @ abc123
Review IDs | F01
Finding F01 | open | Nit | lost rows again
Review IDs | none
"""
        for status in ("", "Finding F01 | deferred | ticket #842 | user approved in turn 9",
                       "Finding F01 | accepted | user approved in turn 9 | lost rows"):
            self.assertNotEqual(self.check_ledger(ledger + status).returncode, 0)

    def test_advisories_need_no_decision_or_implicit_acceptance(self):
        for level in ("Optional", "Nit", "FYI"):
            text = f"Review IDs | F01\nFinding F01 | open | {level} | formatting\n"
            self.assertEqual(self.check_ledger(text).returncode, 0)
            self.assertEqual(self.check_ledger(text + "Finding F01 | noted | information | no decision").returncode, 0)
            self.assertNotEqual(self.check_ledger(text + "Finding F01 | selected | user approved F01 turn 2 | formatting").returncode, 0)
        self.assertNotEqual(self.check_ledger(self.REQUIRED + "Finding F01 | noted | information | no decision").returncode, 0)
        self.assertNotEqual(self.check_ledger(self.REQUIRED.replace("slow", "current: slow") +
                            "Finding F01 | accepted | user approved F01 in turn 2 | impact").returncode, 0)

    def test_handover_checks_the_ledger_after_review_but_allows_questions(self):
        self.check_ledger("Review IDs | F01\nFinding F01 | open | Optional | new behavior")
        events = self.turn(tool("Edit", file_path=self.repo_file), self.review())
        self.assertIsNone(self.run_hook(events))
        events.append({"type": "assistant", "message": {"content": [
            {"type": "text", "text": "**Review:** no blockers left."}]}})
        self.assertIsNone(self.run_hook(events))

    def test_resumed_handover_requires_all_previous_ids_even_with_a_skip(self):
        ledger = "Review IDs | F01 F02\nFinding F01 | open | Critical | dropped rows\n"
        ledger += "Finding F01 | rejected | wrong version | parser.py:42\n"
        self.check_ledger(ledger)
        events = self.turn(tool("Bash", command="echo 'Phase 5: review skipped (docs-only, typo)'"))
        events.append({"type": "assistant", "message": {"content": [
            {"type": "text", "text": "Review: no new findings"}]}})
        self.assertIn("F02", self.run_hook(events)["reason"])
        self.check_ledger(ledger + "Finding F02 | open | Optional | new behavior\n"
                          "Finding F02 | accepted | user approved in turn 6 | labels wrap")
        self.assertIsNone(self.run_hook(events))

    def test_decisions_alone_can_finish_a_review_after_the_last_blocker(self):
        ledger = self.REQUIRED + """Finding F01 | fixed | timeout red to green | verified by Opus @ abc123
Review IDs | F02 F03 F04
Finding F02 | open | Optional | labels wrap
Finding F03 | open | Nit | inconsistent spacing
Finding F04 | open | FYI | legacy alias remains
Phase 5: independent read (codex, 0 Critical/Required)
"""
        path = Path(self.repo_file).parent / ".n2i-dev-cycle" / "progress.md"
        events = self.turn(tool("Edit", file_path=str(path)))
        handover = {"type": "assistant", "message": {"content": [{"type": "text", "text": "Review: complete"}]}}
        self.assertEqual(self.check_ledger(ledger).returncode, 0)
        self.assertIsNone(self.run_hook(events))
        self.assertIsNone(self.run_hook(events + [handover]))
        decisions = """Finding F02 | deferred | ticket #42 | user approved F02 in turn 9
Finding F03 | rejected | spacing matches spec | spec line 18
Finding F04 | accepted | user approved F04 in turn 9 | legacy alias remains
"""
        self.assertEqual(self.check_ledger(ledger + decisions).returncode, 0)
        self.assertIsNone(self.run_hook(events + [handover]))

    def test_a_decision_cannot_clear_the_same_id_in_an_older_ticket(self):
        archive = Path(self.repo_file).parent / ".n2i-dev-cycle" / "archive"
        archive.mkdir()
        (archive / "progress.10.md").write_text(self.DEFERRED)
        ledger = """Review IDs | F01
Finding F01 | open | Optional | duplicated formatting rule
Finding F01 | accepted | user approved F01 in turn 9 | keep both copies
"""
        result = self.check_ledger(ledger)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("F01 in archive/progress.10.md", result.stdout)
        for options in (("--due", "development"), ("--closing", "#842")):
            with self.subTest(options=options):
                result = self.check_ledger(ledger, *options)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("F01 in archive/progress.10.md", result.stderr)

    def test_a_selected_optional_fix_still_needs_independent_verification(self):
        ledger = "Review IDs | F01\nFinding F01 | open | Optional | labels wrap\n"
        fixed = "Finding F01 | fixed | wrapping test red to green | verified by {} @ abc123"
        self.assertNotEqual(self.check_ledger(ledger + fixed.format("self")).returncode, 0)
        self.assertEqual(self.check_ledger(ledger + fixed.format("Opus")).returncode, 0)

    def test_intermediate_stops_do_not_force_review_or_clear_readiness(self):
        events = self.turn(tool("Edit", file_path=self.repo_file))
        for message in ("Checkpoint. Continue?", "Review: blocked on F01", "Review: in progress"):
            reply = {"type": "assistant", "message": {"content": [{"type": "text", "text": message}]}}
            self.assertIsNone(self.run_hook(events + [reply]))
        events += [tool("Bash", command="echo 'Phase 5: review skipped'"), result()]
        reply = {"type": "assistant", "message": {"content": [{"type": "text", "text": "Review: ready"}]}}
        self.assertEqual(self.run_hook(events + [reply])["decision"], "block")

    def test_pretool_requires_reservation_before_review_or_publication(self):
        for name, inp in (("Agent", {"subagent_type": "n2i-prepush-reviewer", "prompt": FULL_PROMPT}),
                          ("Bash", {"command": "codex exec -s read-only"}),
                          ("Bash", {"command": "git push origin feature"})):
            payload = dict(tool_name=name, tool_input=inp, cwd=str(Path(self.repo_file).parent))
            out = subprocess.check_output([sys.executable, str(HOOK)], input=json.dumps(payload), text=True)
            self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_prompt_requires_delta_ids_checks_and_configured_headings(self):
        import runpy
        check = runpy.run_path(str(HOOK))["missing_from_prompt"]
        root = Path(self.repo_file).parent
        prompt = "Round: delta\nFindings to verify: F01\n" + FULL_PROMPT
        self.assertFalse(check(prompt, {root}))
        self.assertTrue(check(prompt.replace("F01", "none"), {root}))
        self.assertTrue(check(prompt.replace("Production-critical", "other"), {root}))
        (root / ".n2i-dev-cycle/config").write_text("REVIEW_CHECKLIST=rules.md\n")
        self.assertTrue(check(prompt, {root}))
        (root / "rules.md").write_text("### Order stability\n")
        self.assertEqual(check(prompt, {root}), ["Order stability"])
        self.assertFalse(check(prompt + "\nOrder stability", {root}))

    def test_handover_checks_all_current_turn_edit_roots(self):
        self.check_ledger("Review IDs | none\n")
        other = Path(self.plain_file).parent / ".n2i-dev-cycle"
        other.mkdir()
        (other / "progress.md").write_text("Review IDs | F01\nFinding F01 | open | Required | missing label\n")
        done = {"type": "assistant", "message": {"content": [{"type": "text", "text": "Review: complete"}]}}
        for name, field in (("Edit", "file_path"), ("Write", "file_path"), ("NotebookEdit", "notebook_path")):
            events = self.turn(tool(name, **{field: self.plain_file}), tool("Write", file_path=self.repo_file))
            self.assertIn("plain", self.run_hook(events + [done])["reason"])
            self.assertIsNone(self.run_hook(events + [user("another task"), done]))

    def test_failed_edit_excludes_only_the_matching_tool_call(self):
        self.check_ledger("Review IDs | none\n")
        other = Path(self.plain_file).parent / ".n2i-dev-cycle"
        other.mkdir()
        (other / "progress.md").write_text("Review IDs | F01\nFinding F01 | open | Required | missing label\n")
        done = {"type": "assistant", "message": {"content": [{"type": "text", "text": "Review: complete"}]}}
        for name, field in (("Edit", "file_path"), ("Write", "file_path"), ("NotebookEdit", "notebook_path")):
            with self.subTest(name=name):
                events = self.turn(tool(name, **{field: self.plain_file}))
                events[1]["message"]["content"][0]["id"] = "attempt"
                events[2]["message"]["content"][0].update(tool_use_id="attempt", is_error=True)
                self.assertIsNone(self.run_hook(events + [done]))
                other_call = tool("Write", file_path=self.plain_file)
                other_call["message"]["content"][0]["id"] = "saved"
                saved = result()
                saved["message"]["content"][0].update(tool_use_id="saved", is_error=False)
                self.assertIn("plain", self.run_hook(events + [other_call, saved, done])["reason"])
                events[2]["message"]["content"][0]["tool_use_id"] = "unrelated"
                self.assertIn("plain", self.run_hook(events + [done])["reason"])


if __name__ == "__main__":
    unittest.main()
