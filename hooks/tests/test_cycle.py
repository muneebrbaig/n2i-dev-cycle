"""Exercise both manifests' shared policy with synthetic inputs and no live reviewers."""
import concurrent.futures
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cycle


class CycleTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ledger = self.root / ".n2i-dev-cycle/progress.md"
        self.ledger.parent.mkdir()
        self.ledger.write_text("# example — parcel labels\n")
        self.code = self.root / "labels.py"
        self.code.write_text("color = 'blue'\n")
        self.config = self.ledger.with_name("config")
        self.config.write_text("CODEX=review\n")
        self.base = "a" * 40
        git = patch.object(cycle, "revision", side_effect=lambda *args: self.base)
        git.start()
        self.addCleanup(git.stop)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.check = dict(name="unit", argv=[sys.executable, "-c", "print('1 passed')"],
                          kind="suite", environment="python, local fixtures")

    def call(self, action, **args):
        return cycle.transition(self.ledger, action, args)

    def start(self, risk="standard", **extra):
        self.call("start", scope="example", base="main", risk=risk, checks=[self.check], **extra)

    def validate(self):
        self.call("run", name="unit")
        self.call("scan", evidence="No weakened checks or stale readers. RED guard checked.")

    def reserve(self, role="contract", stage="code", **extra):
        if stage == "plan":
            extra.setdefault("plan_digest", cycle.digest("corrected plan" if role == "verify" else "plan"))
        return self.call("reserve", role=role, stage=stage, **extra)["token"]

    def finish(self, token, ids=None, **extra):
        self.call("use", token=token)
        self.call("report", token=token, ids=ids or [], evidence="Traced old and new labels", **extra)

    def discovery(self):
        self.start()
        self.validate()
        token = self.reserve()
        self.finish(token, ["F01"])
        self.append("Finding F01 | open | Required | current: label loses color, labels.py:1, violates printable contract")

    def append(self, line):
        with self.ledger.open("a") as f:
            print(line, file=f)

    def batch(self):
        self.call("batch", stage="code", cases={"F01": "Print label with no color. Expect blue."})

    def fix(self):
        self.discovery()
        self.batch()
        self.code.write_text("color = 'blue' if missing else supplied\n")
        self.validate()
        return self.reserve("verify")

    def omitted(self):
        self.discovery()
        self.append("Review IDs | F02 F03\nFinding F02 | open | Critical | wrong address")
        self.append("Finding F03 | open | Nit | wrapping")
        # The legacy registration omitted two cases from the independent report.
        self.append(cycle.PREFIX + json.dumps(dict(action="batch", batch="old", stage="code",
                                                   cases={"F01": "blue"}, snapshot=self.call("status")["snapshot"])))
        self.code.write_text("color = 'navy'\n")
        self.validate()
        slot = dict(action="reserve", role="verify", stage="code", token="b" * 32, batch="old",
                    snapshot=self.call("status")["snapshot"])
        token = slot["token"]
        self.append(cycle.PREFIX + json.dumps(slot))
        self.call("use", token=token)
        report = self.ledger.with_name("reader.txt")
        report.write_text("| F01 | RESOLVED | blue |\n| F02 | **RESOLVED** | address |\nF03: RESOLVED — wrapped\n")
        event = dict(slot, action="report", ids=[], evidence=report.name,
                     verdicts={"F01": "resolved"}, proof={"F01": "blue"})
        self.append(cycle.PREFIX + json.dumps(event))
        for key in ("F01", "F02", "F03"):
            proof = "blue" if key == "F01" else f"reader.txt row {key}"
            self.append(f"Finding {key} | fixed | {proof} | verified by {token} @ {slot['snapshot']}")
        return report, {"F02": token, "F03": token}

    def test_reconcile_preserves_history_and_rechecks_evidence(self):
        report, sources = self.omitted()
        before = self.ledger.read_text()
        with self.assertRaisesRegex(ValueError, "F02.*F03"):
            self.call("ready")
        preview = self.call("reconcile", sources=sources, dry_run=True)
        self.assertEqual(before, self.ledger.read_text())
        args = dict(sources=sources, digest=preview["digest"], reason="omitted rows")
        with self.assertRaises(ValueError):
            self.call("reconcile", **args)
        args["approval"] = "turn 9 for both rows"
        with self.assertRaises(ValueError):
            self.call("reconcile", **dict(args, sources={"F02": sources["F02"]}))
        original = report.read_text()
        report.write_text(original + "changed\n")
        with self.assertRaises(ValueError):
            self.call("reconcile", **args)
        report.write_text(original)
        self.call("reconcile", **args)
        self.assertTrue(self.ledger.read_text().startswith(before))
        self.call("ready")
        with self.assertRaises(ValueError):
            self.call("reconcile", **dict(args, approval="turn 10"))
        report.write_text(original + "changed\n")
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_reconcile_rejects_reused_decisions_and_duplicate_dispatch(self):
        _, sources = self.omitted()
        self.call("extend", kind="blind", approval="turn 2", reason="different decision", ids=[])
        preview = self.call("reconcile", sources=sources, dry_run=True)
        with self.assertRaisesRegex(ValueError, "Decision already used"):
            self.call("reconcile", sources=sources, digest=preview["digest"], reason="missing", approval="turn 2")
        self.append(cycle.PREFIX + json.dumps(dict(action="use", token=sources["F02"])))
        with self.assertRaises(ValueError):
            self.call("reconcile", sources=sources, dry_run=True)

    def test_reconciliation_rejects_ambiguous_or_unbound_rows(self):
        report, sources = self.omitted()
        original, ledger = report.read_text(), self.ledger.read_text()
        for replacement in ("PARTIAL", "OPEN", "REGRESSED", "UNVERIFIED", "NOT RESOLVED", "RE**SOLVED", ""):
            report.write_text(original.replace("**RESOLVED**", replacement))
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                self.call("reconcile", sources=sources, dry_run=True)
        for extra in ("F02: PARTIAL — missing\n", "| F02 | RESOLVED | repeated |\n", "F02 is still open\n"):
            report.write_text(original + extra)
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.call("reconcile", sources=sources, dry_run=True)
        report.write_text(original)
        for change in (ledger.replace("reader.txt row F02", "reader.txt row F03"),
                       ledger.replace('"action": "use"', '"action": "missing"'),
                       ledger.replace(" @ ", " @ wrong"),
                       ledger + "Finding F02 | open | Critical | new failure\n",
                       ledger.replace("reader.txt", "../reader.txt"),
                       ledger.replace('"role": "verify"', '"role": "execution"', 1)):
            self.ledger.write_text(change)
            with self.assertRaises(ValueError):
                self.call("reconcile", sources=sources, dry_run=True)
        self.ledger.write_text(ledger)
        report.unlink()
        with self.assertRaises(ValueError):
            self.call("reconcile", sources=sources, dry_run=True)

    def test_later_report_invalidates_omitted_resolution(self):
        report, sources = self.omitted()
        later = report.with_name("later.txt")
        later.write_text("F02: PARTIAL — not printable\n")
        self.append(cycle.PREFIX + json.dumps(dict(action="report", role="verify", stage="code",
                                                   token="later", evidence=later.name, verdicts={}, ids=[])))
        with self.assertRaisesRegex(ValueError, "F02"):
            self.call("reconcile", sources=sources, dry_run=True)

    def test_register_exact_file_inventory_before_consuming_report(self):
        token = self.fix()
        self.call("use", token=token)
        report = self.ledger.with_name("check.txt")
        report.write_text("| F02 | RESOLVED | font |\n")
        args = dict(token=token, evidence=report.name, ids=[], verdicts={"F01": "resolved"}, proof={"F01": "blue"})
        with self.assertRaisesRegex(ValueError, "missing.*F01.*extra.*F02"):
            self.call("report", **args)
        report.write_text("| F01 | PARTIAL | font |\n")
        with self.assertRaisesRegex(ValueError, "F01"):
            self.call("report", **args)
        with self.assertRaisesRegex(ValueError, "missing.*F01.*extra.*F03"):
            self.call("report", **dict(args, verdicts={"F03": "resolved"}))
        with self.assertRaisesRegex(ValueError, "F01"):
            self.call("report", **dict(args, evidence="F01: PARTIAL — missing"))
        self.append("Review IDs | F02\nFinding F02 | open | Nit | font")
        report.write_text("| F01 | RESOLVED | blue |\n| F02 | PARTIAL | font |\n")
        with self.assertRaises(ValueError):
            self.call("report", **args, observations={"F01": "partial"})
        self.call("report", **args, observations={"F02": "partial"})
        self.call("ready")
        report.write_text("F01: OPEN — still missing\n")
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_mixed_implementation_keeps_both_budgets_and_code_discovery(self):
        self.start("high")
        self.finish(self.reserve("contract", "plan"), ["F01"])
        self.append("Finding F01 | open | Required | current: color")
        self.append("Review IDs | F02\nFinding F02 | open | Critical | address")
        self.call("batch", stage="code", implementation=True, cases={"F01": "blue", "F02": "street"})
        for stage in ("plan", "code"):
            self.assertEqual(self.call("status", stage=stage)["spent"], 1)
        self.validate()
        with self.assertRaisesRegex(ValueError, "No fix delta"):
            self.reserve("verify")
        self.code.write_text("color = 'navy'\n")
        self.validate()
        self.finish(self.reserve("verify"), verdicts={"F01": "resolved", "F02": "resolved"},
                    proof={"F01": "blue checked", "F02": "street checked"})
        with self.assertRaises(ValueError):
            self.call("ready")
        self.finish(self.reserve())
        self.finish(self.reserve("execution"))
        self.call("ready")

    def test_reconcile_appends_absent_row_without_releasing_a_stop(self):
        _, sources = self.omitted()
        self.ledger.write_text(self.ledger.read_text().split("Finding F03 | fixed")[0])
        self.call("stop", reason="await scope decision")
        preview = self.call("reconcile", sources=sources, dry_run=True)
        self.call("reconcile", sources=sources, digest=preview["digest"], approval="turn 7", reason="missing rows")
        self.assertFalse(cycle.GATE["check_ledgers"](self.ledger))
        with self.assertRaisesRegex(ValueError, "Stopped"):
            self.call("ready")
        before = self.ledger.read_text()
        self.ledger.write_text(before.replace("wrong address", "different address"))
        self.assertTrue(cycle.GATE["check_ledgers"](self.ledger))
        self.ledger.write_text(before)
        self.append("Finding F02 | open | Critical | regression")
        self.append(next(line for line in before.splitlines() if line.startswith("Finding F02 | fixed")))
        self.assertTrue(cycle.GATE["check_ledgers"](self.ledger))

    def test_reconcile_rejects_conflicting_registered_rows_and_later_discovery(self):
        report, sources = self.omitted()
        original = report.read_text()
        report.write_text(original.replace("F01 | RESOLVED", "F01 | PARTIAL"))
        with self.assertRaises(ValueError):
            self.call("reconcile", sources=sources, dry_run=True)
        report.write_text(original)
        later = report.with_name("later.txt")
        later.write_text("| F03 | OPEN | still wraps |\n")
        self.append(cycle.PREFIX + json.dumps(dict(action="report", stage="code", role="contract",
                                                   token="later", evidence=later.name, ids=[])))
        with self.assertRaisesRegex(ValueError, "F03"):
            self.call("reconcile", sources=sources, dry_run=True)

    def test_selected_partial_requires_disposition_and_resume(self):
        self.start("low")
        self.append("Review IDs | F01\nFinding F01 | open | Optional | spacing")
        self.append("Finding F01 | selected | user approved F01 turn 1 | fit width")
        self.batch()
        self.code.write_text("width = 40\n")
        self.validate()
        self.finish(self.reserve("verify"), verdicts={"F01": "partial"}, proof={"F01": "narrow case fails"})
        status = self.call("status")
        self.assertEqual(status["active"], ["F01"])
        self.assertEqual(status["stopped"]["ids"], ["F01"])
        self.append("Finding F01 | deferred | ticket #7 | user approved F01 turn 2")
        self.call("extend", kind="resume", ids=[], reason="deferral", approval="turn 3")
        self.call("resume")
        self.call("ready")

    def test_mixed_batch_cannot_reuse_either_stage_allowance(self):
        self.start("high")
        self.finish(self.reserve("contract", "plan"), ["F01", "F02"])
        self.append("Finding F01 | open | Required | current: first plan gap")
        self.call("batch", stage="plan", cases={"F01": "field"})
        self.finish(self.reserve("verify", "plan"), verdicts={"F01": "resolved"}, proof={"F01": "field"})
        self.append("Finding F02 | open | Required | current: another plan gap")
        self.append("Finding F01 | open | Critical | missing in implementation")
        cases = {"F01": "field on disk", "F02": "address"}
        with self.assertRaisesRegex(ValueError, "approval"):
            self.call("batch", implementation=True, cases=cases)
        self.call("extend", stage="plan", ids=sorted(cases), kind="batch", approval="turn 6", reason="both")
        batch = self.call("batch", implementation=True, cases=cases)
        self.assertEqual(batch["origins"], {"F01": "code", "F02": "plan"})
        self.assertEqual(self.call("status", stage="plan")["spent"], 2)
        self.call("extend", stage="plan", ids=sorted(cases), kind="batch", approval="turn 7", reason="separate")
        with self.assertRaises(ValueError):
            self.call("batch", stage="plan", cases={"F02": "reuse"})

    def test_duplicate_dispatch_across_sessions_and_provider_changes(self):
        self.start()
        self.validate()
        token = self.reserve()
        self.append("Phase 8: pushed")
        with self.assertRaises(ValueError):
            self.reserve()
        self.call("use", token=token)
        with self.assertRaises(ValueError):
            self.call("use", token=token)
        with self.assertRaises(ValueError):
            self.call("ready")
        with self.assertRaises(ValueError):
            self.start()

    def test_atomic_reservation(self):
        self.start()
        self.validate()

        def attempt(_):
            try:
                self.reserve()
                return True
            except ValueError:
                return False
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(attempt, range(2))), 1)

    def test_parallel_reviews_share_snapshot_and_wait_for_both(self):
        self.start("high")
        self.finish(self.reserve("contract", "plan"))
        self.validate()
        a, b = self.reserve(), self.reserve("execution")
        self.finish(a)
        with self.assertRaises(ValueError):
            self.call("ready")
        self.finish(b)
        self.call("ready")
        with self.assertRaises(ValueError):
            self.reserve("blind")

    def test_drift_invalidates_pending_review(self):
        self.start()
        self.validate()
        token = self.reserve()
        (self.root / "new.py").touch()
        with self.assertRaises(ValueError):
            self.finish(token)

    def test_same_delta_cannot_run_twice(self):
        token = self.fix()
        with self.assertRaises(ValueError):
            self.reserve("verify")
        self.finish(token, verdicts={"F01": "resolved"}, proof={"F01": "Missing color RED then GREEN"})
        self.call("ready")
        self.append("Phase 7: resumed")
        with self.assertRaises(ValueError):
            self.reserve("verify")

    def test_partial_verification_stops_even_with_budget(self):
        self.config.write_text("REVIEW_ROUNDS_MAX=3\n")
        token = self.fix()
        self.finish(token, verdicts={"F01": "partial"}, proof={"F01": "Color still missing on reprint"})
        for action in (self.batch, self.reserve, lambda: self.call("ready")):
            with self.assertRaises(ValueError):
                action()

    def test_batch_cannot_expand_to_advisory_or_unknown_ids(self):
        self.discovery()
        self.append("Review IDs | F02\nFinding F02 | open | Optional | nicer font")
        with self.assertRaises(ValueError):
            self.call("batch", stage="code", cases={"F01": "blue", "F02": "font"})
        with self.assertRaises(ValueError):
            self.call("batch", stage="code", cases={"F99": "font"})

    def test_decisions_reuse_evidence_but_input_changes_invalidate(self):
        self.start("low")
        self.validate()
        self.append("Review IDs | F01\nFinding F01 | open | FYI | blue is default")
        self.call("ready")
        with patch.dict(os.environ, {"TZ": "Antarctica/Troll"}):
            with self.assertRaises(ValueError):
                self.call("ready")
        self.call("ready")
        self.base = "b" * 40
        with self.assertRaises(ValueError):
            self.call("ready")
        self.base = "a" * 40
        self.config.write_text("CODEX=off\n")
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_failed_run_never_counts(self):
        self.check["argv"][-1] = "raise SystemExit(1)"
        self.start("low")
        with self.assertRaises(ValueError):
            self.call("run", name="unit")
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_current_required_cannot_be_accepted(self):
        self.discovery()
        self.append("Finding F01 | accepted | user approved F01 turn 6 | blank label")
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_existing_published_review_is_never_reset_by_start(self):
        for line in ("Phase 5: review run (0 Critical/Required fixed)", "Phase 8: pushed",
                     "Full review | example | initial"):
            self.ledger.write_text("# example\n" + line + "\n")
            with self.assertRaises(ValueError):
                self.start()

    def test_publication_matches_single_exact_grant(self):
        self.start("low")
        self.validate()
        with patch.object(cycle, "git", wraps=cycle.git) as command, patch.object(cycle, "scan_secrets", return_value=[]):
            original = command._mock_wraps
            command.side_effect = lambda root, *args: b"" if args[0] == "status" else original(root, *args)
            grant = self.call("publish", approval="turn 6 push", command="git push origin feature")
            with self.assertRaises(ValueError):
                self.call("ship", token=grant["token"], command="git push origin other")
            self.call("ship", token=grant["token"], command=grant["command"])
            with self.assertRaises(ValueError):
                self.call("ship", token=grant["token"], command=grant["command"])

    def test_same_route_for_native_runtimes(self):
        for risk in ("trivial", "low", "standard", "high", "architectural"):
            for mode in ("off", "review", "plan+review"):
                route = cycle.routes(risk, {"CODEX": mode})
                self.assertEqual("contract" in route["code"], risk not in ("low", "trivial"))
                self.assertEqual("execution" in route["code"], risk in cycle.PLAN)
                self.assertEqual("execution" in route["plan"], risk in cycle.PLAN and mode == "plan+review")

    def test_prior_reviews_can_be_adopted_without_restarting(self):
        self.append("Phase 5: review run (0 Critical/Required fixed)\nReview IDs | none\nPhase 8: pushed")
        self.start(reconciled="Reviewed unchanged published candidate", covered=["code"], spent=1)
        self.validate()
        self.call("ready")
        with self.assertRaises(ValueError):
            self.reserve()

    def test_selected_advisory_requires_a_real_verification(self):
        self.start("low")
        self.validate()
        self.append("Review IDs | F01\nFinding F01 | open | Optional | label alignment")
        self.append("Finding F01 | noted | scope unchanged | no decision")
        self.call("ready")
        self.append("Finding F01 | selected | user approved F01 turn 4 | align label")
        with self.assertRaises(ValueError):
            self.call("ready")
        self.batch()
        with self.assertRaises(ValueError):
            self.reserve("verify")

    def test_new_default_or_consumer_stops_the_batch(self):
        self.discovery()
        self.batch()
        self.call("stop", reason="Would change an unrelated default")
        with self.assertRaises(ValueError):
            self.reserve("verify")
        with self.assertRaises(ValueError):
            self.batch()

    def test_incomplete_verdict_cannot_close_a_fix(self):
        token = self.fix()
        with self.assertRaises(ValueError):
            self.finish(token, verdicts={}, proof={})
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_config_is_data(self):
        self.config.write_text('BACKEND_VALIDATE_CMD=cd web && npm test\nREVIEW_READ=one two\n')
        self.assertEqual(cycle.config(self.config)["BACKEND_VALIDATE_CMD"], "cd web && npm test")

    def test_extra_review_approval_cannot_be_replayed(self):
        self.start()
        self.validate()
        self.finish(self.reserve())
        self.call("extend", kind="blind", reason="new integration uncertainty", ids=[], approval="turn 7")
        self.finish(self.reserve("blind"))
        with self.assertRaises(ValueError):
            self.reserve("blind")

    def test_focused_run_cannot_replace_a_suite(self):
        self.check["kind"] = "focused"
        with self.assertRaises(ValueError):
            self.start("low")

    def test_silenced_check_or_unverified_scan_blocks_readiness(self):
        self.start("low")
        self.call("run", name="unit")
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_scan_fails_closed_and_detects_outgoing_changes(self):
        import runpy
        scan = runpy.run_path(str(Path(cycle.__file__).with_name("pre-push-secret-scan.py")))["check"]
        with self.assertRaises(ValueError):
            scan(self.root, "missing")
        with patch.dict(scan.__globals__, {"outgoing": lambda *args: "+a = 1\n"}):
            self.assertEqual(scan(self.root, "main"), [])
            self.ledger.with_name("notes.md").write_text("token = " + repr("t" * 25))
            self.assertTrue(scan(self.root, "main"))

    def test_failed_scan_blocks_publication(self):
        self.start("low")
        self.validate()
        with patch.object(cycle, "scan_secrets", return_value=["hit"]):
            with self.assertRaisesRegex(ValueError, "secret"):
                self.call("publish", approval="turn 8", command="git push origin label")

    def test_operational_stop_and_retry_preserve_pending_slot(self):
        self.start()
        self.validate()
        token = self.reserve()
        self.call("use", token=token)
        self.call("retry", token=token, failure="provider unavailable", no_report=True)
        self.call("use", token=token)
        with self.assertRaises(ValueError):
            self.call("retry", token=token, failure="no provider", no_report=True)

    def test_changed_scope_requires_new_evidence_without_new_discovery(self):
        self.start("low")
        self.validate()
        self.call("amend", approval="turn 6", risk="high", reason="shared contract")
        with self.assertRaises(ValueError):
            self.call("ready")
        self.assertIn("execution", self.call("status")["roles"]["code"])

    def test_legacy_review_cannot_authorize_new_unverified_fixes(self):
        self.append("Phase 8: published\nReview IDs | none")
        self.start(reconciled="Prior coverage verified", covered=["code"], spent=1)
        self.validate()
        self.append("Review IDs | F02\nFinding F02 | open | Required | current: missing value")
        self.append("Finding F02 | fixed | test passes | verified by reader @ other")
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_unknown_work_after_discovery_cannot_be_laundered_by_batch(self):
        self.discovery()
        self.code.write_text("color = 'red'\n")
        with self.assertRaises(ValueError):
            self.batch()

    def test_inputs_scope_validation_reuse(self):
        self.check["inputs"] = ["labels.py"]
        self.start("low")
        self.validate()
        (self.root / "help.txt").write_text("updated")
        self.assertTrue(self.call("run", name="unit")["reused"])
        self.code.write_text("color = 'red'\n")
        with self.assertRaises(ValueError):
            self.call("evidence")

    def test_wrong_origin_and_unverified_fixes_fail(self):
        self.start("low")
        self.validate()
        self.append("Review IDs | F10\nFinding F10 | open | Required | no origin")
        self.append("Finding F10 | accepted | user approved F10 turn 8 | printer")
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_critical_direct_regression_stops_further_work(self):
        token = self.fix()
        self.finish(token, ["F02"], verdicts={"F01": "resolved"}, proof={"F01": "RED then GREEN"}, blocker=True)
        self.append("Finding F02 | open | Critical | label assigned to wrong recipient")
        with self.assertRaises(ValueError):
            self.batch()
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_pretool_consumes_one_matching_reservation(self):
        self.start()
        self.validate()
        token = self.reserve()
        checks = "\n".join(cycle.GATE["standing_checks"]())
        payload = {"tool_name": "Agent", "cwd": str(self.root), "tool_input": {
            "subagent_type": "n2i-prepush-reviewer",
            "prompt": f"Cycle-Review: {token}\nRole: contract.\nRound: full.\n" + checks}}
        cycle.GATE["before_tool"](payload)
        with self.assertRaises(ValueError):
            cycle.GATE["before_tool"](payload)
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_plan_verification_cannot_replace_code_review(self):
        self.start("architectural")
        self.finish(self.reserve("contract", "plan"), ["F01"])
        self.append("Finding F01 | open | Required | current: plan lacks field")
        self.call("batch", stage="plan", cases={"F01": "include required field"})
        self.finish(self.reserve("verify", "plan"), verdicts={"F01": "resolved"},
                    proof={"F01": "corrected contract includes field"})
        self.validate()
        with self.assertRaises(ValueError):
            self.call("ready")
        self.finish(self.reserve())
        self.finish(self.reserve("execution"))
        self.call("ready")

    def test_same_inputs_across_decisions_are_reused_but_failure_supersedes(self):
        self.start("low")
        self.validate()
        self.append("Phase 7: no code changes")
        self.assertTrue(self.call("run", name="unit")["reused"])
        with patch.object(cycle, "execute", return_value=1):
            with self.assertRaises(ValueError):
                self.call("run", name="unit", force=True)
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_no_change_relabel_cannot_bypass_failed_verification(self):
        token = self.fix()
        self.finish(token, verdicts={"F01": "partial"}, proof={"F01": "case incomplete"})
        self.call("extend", kind="resume", reason="try smaller change", approval="turn 8", ids=["F01"])
        self.call("resume")
        self.call("extend", kind="batch", reason="retry", approval="turn 9", ids=["F01"])
        self.batch()
        with self.assertRaises(ValueError):
            self.reserve("verify")

    def test_frozen_scope_cannot_move_to_another_ticket(self):
        self.start("low")
        self.ledger.write_text(self.ledger.read_text().replace("# example", "# another"))
        with self.assertRaises(ValueError):
            self.validate()

    def test_stale_reservation_needs_explicit_recovery(self):
        self.start()
        self.validate()
        token = self.reserve()
        self.call("use", token=token)
        self.code.write_text("color = 'orange'\n")
        with self.assertRaises(ValueError):
            self.call("recover", token=token)
        self.call("recover", token=token, approval="turn 3", reason="review invalidated by change")
        self.call("amend", approval="turn 3b", reason="reconcile base", base="next")
        self.validate()
        with self.assertRaises(ValueError):
            self.call("ready")
        with self.assertRaises(ValueError):
            self.reserve()
        self.call("extend", kind="blind", ids=[], reason="changed candidate", approval="turn 4")
        self.finish(self.reserve("blind"))
        self.call("ready")

    def test_uncommitted_and_published_legacy_states_are_distinct(self):
        self.append("Phase 5: independent read (reviewer, 0 Critical/Required)\nReview IDs | none")
        with self.assertRaises(ValueError):
            self.start(reconciled="old report", covered=[], spent=0)

    def test_legacy_blocker_cannot_be_downgraded_to_noted(self):
        self.append("Review IDs | F01\nFinding F01 | open | Critical | lost shipment")
        self.start("low", reconciled="history", covered=[], spent=0)
        self.validate()
        self.append("Finding F01 | open | FYI | original report repeated")
        self.append("Finding F01 | noted | information | no change")
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_parallel_plan_requires_same_contract(self):
        self.config.write_text("CODEX=plan+review\n")
        self.start("high")
        self.reserve("contract", "plan")
        with self.assertRaises(ValueError):
            self.reserve("execution", "plan", plan_digest=cycle.digest("another plan"))

    def test_role_mismatch_does_not_consume_token(self):
        self.start()
        self.validate()
        token = self.reserve()
        prompt = f"Cycle-Review: {token}\nRole: execution.\nRound: full.\n"
        with self.assertRaises(ValueError):
            cycle.GATE["before_tool"]({"tool_name": "Agent", "cwd": str(self.root), "tool_input": {
                "prompt": prompt + "\n".join(cycle.GATE["standing_checks"]())}})
        self.finish(token)

    def test_agent_session_variables_do_not_stale_a_receipt(self):
        self.start("low")
        self.validate()
        for name in ("CLAUDE_PID", "CLAUDE_EFFORT", "CLAUDE_PROJECT_DIR", "CLAUDE_CODE_CHILD_SESSION"):
            with self.subTest(name=name), patch.dict(os.environ, {name: "other"}):
                self.call("ready")

    def test_hooks_compare_content_not_their_own_environment(self):
        self.start("low")
        self.validate()
        with patch.dict(os.environ, {"PATH": os.environ["PATH"] + os.pathsep + "/hook/bin"}):
            with self.assertRaises(ValueError):
                self.call("ready")
            cycle.transition(self.ledger, "ready", {}, hook=True)
            cycle.transition(self.ledger, "evidence", {}, hook=True)
        self.code.write_text("color = 'red'\n")
        with self.assertRaises(ValueError):
            cycle.transition(self.ledger, "ready", {}, hook=True)

    def test_staging_a_deletion_keeps_the_receipt(self):
        subprocess.run(["git", "add", "labels.py"], cwd=self.root, check=True)
        self.code.unlink()
        self.start("low")
        self.validate()
        subprocess.run(["git", "rm", "-q", "--cached", "labels.py"], cwd=self.root, check=True)
        self.call("ready")

    def test_base_moving_past_the_fork_point_keeps_the_receipt(self):
        merged = subprocess.CompletedProcess([], 0, stdout=b"f" * 40 + b"\n")
        real = subprocess.run
        with patch.object(cycle.subprocess, "run",
                          side_effect=lambda argv, **kw: merged if argv[:2] == ["git", "merge-base"] else real(argv, **kw)):
            self.start("low")
            self.validate()
            self.base = "b" * 40
            self.call("ready")
            merged.stdout = b"e" * 40 + b"\n"
            with self.assertRaises(ValueError):
                self.call("ready")

    def test_ledger_stays_available_while_a_check_runs(self):
        self.start("low")

        def check(*args):
            with self.ledger.open() as other:
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.append("Phase 4: noted while testing")
            return 0
        with patch.object(cycle, "execute", side_effect=check):
            self.call("run", name="unit")
        self.assertIn("Phase 4: noted while testing", self.ledger.read_text())
        self.call("scan", evidence="checked")
        self.call("ready")

    def test_one_check_never_runs_twice_at_once(self):
        self.start("low")
        running, peak = [], []

        def check(*args):
            running.append(1)
            peak.append(len(running))
            time.sleep(0.2)
            running.pop()
            return 0
        with patch.object(cycle, "execute", side_effect=check):
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                list(pool.map(lambda _: self.call("run", name="unit", force=True), range(2)))
        self.assertEqual(max(peak), 1)

    def gate(self, command):
        cycle.GATE["before_tool"]({"tool_name": "Bash", "cwd": str(self.root), "tool_input": {"command": command}})

    def test_gate_reads_commands_not_quoted_text(self):
        self.config.write_text("")
        self.start("low")
        for command in ("grep -rn 'git push' README.md", 'git commit -m "explain git push"',
                        "grep -n 'codex exec' notes.md", "cat scripts/agy-review.sh", "git stash push"):
            with self.subTest(command=command):
                self.gate(command)
        for command in ("git push", "git -C . push origin main", "git -c a=b --no-pager push", "rtk git push",
                        "make && git push", "ls\ngit push", "echo ok # done\ngit push", "bash -c 'git push'",
                        'echo "$(git push)"', "x=`git push`", 'echo "`git push`"', "(git push)",
                        "ssh host 'git push'", "su deploy -c 'git push'", "git submodule foreach 'git push'",
                        "timeout 60 /usr/bin/git push", "gh -R org/repo pr create",
                        "glab mr create --fill", "codex -m model exec -", "sh /s/agy-review.sh brief out",
                        "echo 'unbalanced; git push"):
            with self.subTest(command=command), self.assertRaises(ValueError):
                self.gate(command)

    def test_gate_leaves_a_completed_ledger_alone(self):
        self.start("low")
        self.append("Phase 9: completed 2026-01-05 | labels")
        self.gate("git push origin main")
        self.append("Phase 7: feedback reopened")
        with self.assertRaises(ValueError):
            self.gate("git push origin main")

    def test_publication_helper_is_not_a_blanket_exemption(self):
        self.start("low")
        payload = {"tool_name": "Bash", "cwd": str(self.root), "tool_input": {}}
        payload["tool_input"]["command"] = """python3 hooks/cycle.py publish '{"command":"git push"}'"""
        cycle.GATE["before_tool"](payload)
        for cmd in ("git push # cycle.py publish ", "git push --dry-run && git push"):
            payload["tool_input"]["command"] = cmd
            with self.assertRaises(ValueError):
                cycle.GATE["before_tool"](payload)

    def test_review_and_checks_reuse_tree_digest(self):
        self.start("low")
        self.validate()
        with patch.object(cycle, "git", wraps=cycle.git) as git:
            self.call("ready")
            self.assertEqual(sum(c.args[1] == "ls-files" for c in git.call_args_list), 1)

    def test_declared_inputs_ignore_session_noise_but_keep_runtime_changes(self):
        self.check["env_keys"] = ["LABEL_FORMAT"]
        self.start("low")
        self.validate()
        with patch.dict(os.environ, {"HOST_SESSION_SERIAL": "fresh"}):
            self.call("ready")
        with patch.dict(os.environ, {"LABEL_FORMAT": "v2"}):
            with self.assertRaises(ValueError):
                self.call("ready")

    def test_code_blocker_cannot_spend_plan_budget(self):
        self.discovery()
        with self.assertRaises(ValueError):
            self.call("batch", stage="plan", cases={"F01": "Check color"})
        self.assertEqual(self.call("status", stage="plan")["spent"], 0)
        self.batch()
        with self.assertRaises(ValueError):
            self.reserve("verify")

    def test_legacy_skip_is_never_discovery_coverage(self):
        self.append("Phase 5: review skipped (bounded, small diff)\nReview IDs | none\nPhase 8: pushed")
        with self.assertRaises(ValueError):
            self.start(reconciled="read old record", covered=["code"], spent=0)
        self.start(reconciled="no review performed", covered=[], spent=0)
        self.validate()
        with self.assertRaises(ValueError):
            self.call("ready")
        self.finish(self.reserve())
        self.call("ready")

    def test_legacy_skip_can_resume_without_inventing_a_review(self):
        self.append("Phase 5: review skipped (bounded, small diff)\nReview IDs | none")
        self.start("low", reconciled="no prior read", covered=[], spent=0)
        self.validate()
        self.call("ready")

    def test_reopened_finding_cannot_replay_receipt(self):
        token = self.fix()
        self.finish(token, verdicts={"F01": "resolved"}, proof={"F01": "RED to GREEN"})
        self.call("ready")
        old = next(line for line in self.ledger.read_text().splitlines() if line.startswith("Finding F01 | fixed"))
        self.append("Finding F01 | open | Required | current: regression")
        self.append(old)
        with self.assertRaises(ValueError):
            self.call("ready")
        self.assertTrue(cycle.GATE["check_ledgers"](self.ledger))

    def test_advisory_repeated_after_selection_stays_selected(self):
        self.start("low")
        self.validate()
        self.append("Review IDs | F01\nFinding F01 | open | Optional | alignment")
        self.append("Finding F01 | selected | user approved F01 turn 4 | align label")
        for severity in ("Optional", "Nit", "FYI"):
            self.append(f"Finding F01 | open | {severity} | repeated suggestion")
            with self.assertRaises(ValueError):
                self.call("ready")
            self.assertEqual(self.call("status")["active"], ["F01"])
        self.batch()
        self.code.write_text("color = 'navy'\n")
        self.validate()
        self.finish(self.reserve("verify"), verdicts={"F01": "resolved"}, proof={"F01": "alignment checked"})
        self.call("ready")

    def test_upgrade_after_discovery_covers_only_changed_inputs_and_new_role(self):
        self.start()
        self.validate()
        self.finish(self.reserve())
        self.code.write_text("color = 'gold'\n")
        self.call("amend", risk="high", approval="turn 5", reason="affects export contract")
        self.finish(self.reserve("contract", "plan"))
        self.validate()
        with self.assertRaises(ValueError):
            self.reserve()
        self.call("extend", kind="gap", ids=[], approval="turn 6", reason="export delta only")
        self.finish(self.reserve("gap"))
        with self.assertRaises(ValueError):
            self.call("ready")
        self.finish(self.reserve("execution"))
        self.call("ready")

    def test_lost_dispatch_requires_explicit_one_time_replacement(self):
        self.start()
        self.validate()
        token = self.reserve()
        self.call("use", token=token)
        self.call("stop", reason="report lost")
        decision = dict(token=token, approval="turn 7", reason="confirmed lost, replace once")
        with self.assertRaises(ValueError):
            self.call("recover", **decision)
        self.call("recover", lost=True, **decision)
        with self.assertRaises(ValueError):
            self.reserve(replaces=token)
        self.call("extend", kind="resume", ids=[], approval="turn 8", reason="continue")
        self.call("resume")
        with self.assertRaises(ValueError):
            self.call("ready")
        with self.assertRaises(ValueError):
            self.reserve()
        self.finish(self.reserve(replaces=token))
        with self.assertRaises(ValueError):
            self.reserve(replaces=token)
        self.call("ready")

    def test_lost_verifier_replaces_only_same_frozen_batch(self):
        token = self.fix()
        self.call("use", token=token)
        self.call("stop", reason="lost response")
        self.call("recover", token=token, lost=True, approval="turn 7", reason="replace missing report")
        self.call("extend", kind="resume", ids=["F01"], approval="turn 8", reason="continue")
        self.call("resume")
        with self.assertRaises(ValueError):
            self.reserve("contract", replaces=token)
        replacement = self.reserve("verify", replaces=token)
        self.finish(replacement, verdicts={"F01": "resolved"}, proof={"F01": "tested fixed color"})
        self.assertEqual(self.call("status")["spent"], 1)
        self.call("ready")
        self.append("Review IDs | F02\nFinding F02 | open | Required | current: missing label")
        self.code.write_text("color = 'pink'\n")
        self.call("extend", kind="batch", ids=["F02"], reason="new failure", approval="turn 9")
        with self.assertRaises(ValueError):
            self.call("batch", cases={"F02": "Check missing label"})

    def test_focused_commands_cannot_count_as_full_suites(self):
        for command in ("pytest -k labels", "python -m pytest -m slow", "pytest tests/test_label.py::test_blue",
                        "dotnet test --filter Name=Blue", "dotnet test --filter=Blue",
                        "npm test -- --testNamePattern=blue", "ng test --include=src/blue.spec.ts",
                        "go test -run Blue", "cargo test test_blue"):
            with self.subTest(command=command), self.assertRaises(ValueError):
                self.call("start", scope="example", base="main", risk="standard",
                          checks=[dict(self.check, argv=command.split())])
            self.assertNotIn("Cycle |", self.ledger.read_text())
        self.start()
        with self.assertRaises(ValueError):
            self.call("amend", approval="turn 3", reason="new runner",
                      checks=[dict(self.check, argv=["pytest", "-k", "blue"])])

    def test_mixed_legacy_history_counts_the_real_read(self):
        self.append("Phase 5: review skipped (minor)\nPhase 5: independent read\nReview IDs | none")
        with self.assertRaises(ValueError):
            self.start(reconciled="review found", covered=[], spent=0)
        self.start(reconciled="matched current diff", covered=["code"], spent=0)
        self.validate()
        self.call("ready")

    def test_upgrading_prior_coverage_requires_the_added_role(self):
        self.append("Phase 5: independent read\nReview IDs | none")
        self.start(reconciled="contract review", covered=["code"], spent=0)
        self.call("amend", risk="high", approval="turn 2", reason="shared default")
        self.finish(self.reserve("contract", "plan"))
        self.validate()
        with self.assertRaises(ValueError):
            self.call("ready")
        self.finish(self.reserve("execution"))
        self.call("ready")

    def test_old_filtered_receipt_no_longer_counts(self):
        self.check["argv"] = ["dotnet", "test", "--filter=Blue"]
        with patch.object(cycle, "filtered_suite", return_value=False, create=True), \
                patch.object(cycle, "execute", return_value=0):
            self.start("low")
            self.validate()
        with self.assertRaises(ValueError):
            self.call("ready")
        with self.assertRaises(ValueError):
            self.call("evidence")

    def test_known_selectors_and_full_discovery_are_distinct(self):
        for command in ("python -m unittest tests.test_labels", "dotnet test --Filter=Blue",
                        "jest tests/blue.test.ts", "vitest run blue.spec.js", "cargo test --quiet test_blue"):
            with self.subTest(command=command):
                self.assertTrue(cycle.filtered_suite(dict(self.check, argv=command.split())))
        for command in ("python -m unittest discover -s tests -t .", "dotnet test App.sln -v minimal",
                        "npm test -- --watch=false", "python -m pytest -q", "cargo test --workspace"):
            with self.subTest(command=command):
                self.assertFalse(cycle.filtered_suite(dict(self.check, argv=command.split())))

    def test_real_plan_route_does_not_own_code_feedback(self):
        self.start("high")
        self.finish(self.reserve("contract", "plan"), ["F01"])
        self.append("Finding F01 | open | Required | current: field omitted")
        self.call("batch", stage="plan", cases={"F01": "require field"})
        self.finish(self.reserve("verify", "plan"), verdicts={"F01": "resolved"},
                    proof={"F01": "plan specifies field"})
        self.validate()
        self.finish(self.reserve())
        self.finish(self.reserve("execution"))
        self.append("Finding F01 | open | Required | current: field missing on disk")
        self.call("extend", stage="plan", kind="batch", ids=["F01"], approval="turn 6", reason="new evidence")
        with self.assertRaises(ValueError):
            self.call("batch", stage="plan", cases={"F01": "check field on disk"})
        self.batch()

    def test_uncertain_publication_and_skipped_tests_do_not_reset_a_read(self):
        for line in ("Phase 8: published", "Phase 5: review run (one test skipped)"):
            self.ledger.write_text("# example\n" + line + "\nReview IDs | none\n")
            with self.subTest(line=line), self.assertRaises(ValueError):
                self.start(reconciled="no recovered report", covered=[], spent=0)

    def test_lost_plan_verifier_must_use_same_corrected_digest(self):
        self.start("high")
        self.finish(self.reserve("contract", "plan"), ["F01"])
        self.append("Finding F01 | open | Required | current: label contract")
        self.call("batch", stage="plan", cases={"F01": "describe fallback"})
        token = self.reserve("verify", "plan")
        self.call("use", token=token)
        self.call("stop", reason="lost plan verification")
        self.call("recover", token=token, lost=True, approval="turn 7", reason="replace plan verdict")
        self.call("extend", kind="resume", stage="plan", ids=["F01"], approval="turn 8", reason="continue")
        self.call("resume", stage="plan")
        with self.assertRaises(ValueError):
            self.reserve("verify", "plan", replaces=token, plan_digest=cycle.digest("different plan"))
        self.finish(self.reserve("verify", "plan", replaces=token), verdicts={"F01": "resolved"},
                    proof={"F01": "checked the same corrected plan"})
        self.validate()
        self.finish(self.reserve())
        self.finish(self.reserve("execution"))
        self.call("ready")

    def test_completed_review_and_skip_on_same_line_preserve_freeze(self):
        for line in ("review run (0 blockers), extra blind read skipped",
                     "review skipped (minor), independent read completed"):
            self.ledger.write_text("# example\nPhase 5: " + line + "\nReview IDs | none\n")
            with self.subTest(line=line):
                with self.assertRaises(ValueError):
                    self.start(reconciled="one completed read", covered=[], spent=0)
                self.start(reconciled="one completed read", covered=["code"], spent=0)
                self.validate()
                self.call("ready")
                with self.assertRaises(ValueError):
                    self.reserve()

    def test_parallel_stale_reads_recover_each_missing_role_once(self):
        self.start("high")
        self.finish(self.reserve("contract", "plan"))
        self.validate()
        tokens = [self.reserve(), self.reserve("execution")]
        for token in tokens:
            self.call("use", token=token)
        self.code.write_text("color = 'cyan'\n")
        for index, token in enumerate(tokens):
            self.call("recover", token=token, approval=f"stale {index}", reason="inputs changed")
        self.validate()
        covered = set()
        for index in range(2):
            with self.assertRaises(ValueError):
                self.call("ready")
            with self.assertRaises(ValueError):
                self.reserve("blind")
            self.call("extend", kind="blind", ids=[], approval=f"review {index}", reason="replace stale read")
            token = self.reserve("blind")
            covered.add(self.call("status")["pending"][0]["covers"])
            self.finish(token)
        self.assertEqual(covered, {"contract", "execution"})
        with self.assertRaises(ValueError):
            self.reserve("blind")
        self.call("ready")

    def test_unused_lost_replacement_can_be_retired_after_base_drift(self):
        self.start()
        self.validate()
        token = self.reserve()
        self.call("use", token=token)
        self.call("stop", reason="report lost")
        self.call("recover", token=token, lost=True, approval="turn 5", reason="replace once")
        retire = dict(token=token, approval="turn 6", reason="base changed")
        with self.assertRaises(ValueError):
            self.call("recover", **retire)
        self.base = "b" * 40
        self.call("extend", kind="resume", ids=[], approval="turn 7", reason="continue")
        self.call("resume")
        self.validate()
        with self.assertRaises(ValueError):
            self.reserve(replaces=token)
        with self.assertRaises(ValueError):
            self.call("recover", token=token, approval="turn 5", reason="base changed")
        self.call("recover", **retire)
        with self.assertRaises(ValueError):
            self.call("recover", token=token, approval="turn 8", reason="repeated retirement")
        with self.assertRaises(ValueError):
            self.call("ready")
        with self.assertRaises(ValueError):
            self.reserve("blind")
        self.call("extend", kind="blind", ids=[], approval="turn 9", reason="review updated base")
        self.finish(self.reserve("blind"))
        self.call("ready")
        self.base = "a" * 40
        self.validate()
        with self.assertRaises(ValueError):
            self.reserve(replaces=token)

    def test_lost_verifier_drift_never_closes_original_batch(self):
        token = self.fix()
        self.call("use", token=token)
        self.call("stop", reason="lost result")
        self.call("recover", token=token, lost=True, approval="turn 5", reason="replace")
        self.base = "b" * 40
        self.call("recover", token=token, approval="turn 6", reason="base changed")
        self.call("extend", kind="resume", ids=["F01"], approval="turn 7", reason="continue")
        self.call("resume")
        self.validate()
        with self.assertRaises(ValueError):
            self.call("ready")
        with self.assertRaises(ValueError):
            self.reserve("verify", replaces=token)
        with self.assertRaises(ValueError):
            self.batch()
        self.call("extend", kind="batch", ids=["F01"], reason="rework on new base", approval="turn 8")
        self.batch()
        self.code.write_text("color = supplied or 'blue'\n")
        self.validate()
        self.finish(self.reserve("verify"), verdicts={"F01": "resolved"}, proof={"F01": "color confirmed"})
        self.assertEqual(self.call("status")["spent"], 2)
        self.call("ready")

    def test_identical_open_during_verification_preserves_frozen_case(self):
        token = self.fix()
        opening = next(line for line in self.ledger.read_text().splitlines()
                       if line.startswith("Finding F01 | open"))
        self.append(opening)
        self.finish(token, verdicts={"F01": "resolved"}, proof={"F01": "default checked"})
        self.call("ready")
        self.append(opening)
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_changed_evidence_during_verification_invalidates_binding(self):
        token = self.fix()
        self.append("Finding F01 | open | Critical | different consumer affected")
        self.finish(token, verdicts={"F01": "resolved"}, proof={"F01": "default checked"})
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_package_selection_and_default_discovery_preserve_full_suites(self):
        for argv in (["pnpm", "--filter", "web", "test", "--", "--watch=false"],
                     ["pnpm", "--filter=web", "run", "test"],
                     ["python", "-m", "unittest", "discover", "-s", "tests", "-p", "test*.py"],
                     ["python", "-m", "unittest", "discover", "--pattern=test*.py"]):
            with self.subTest(argv=argv):
                self.ledger.write_text("# example\n")
                self.check["argv"] = argv
                self.start()
                with patch.object(cycle, "execute", return_value=0):
                    self.validate()
                    self.call("evidence")
        for command in ("pnpm --filter web test -- --filter blue", "pnpm test --filter=blue",
                        "pnpm --filter=web run test -- -t blue", "python -m unittest discover -p test_blue.py",
                        "python -m unittest discover --pattern=test_blue.py", "dotnet test --filter Blue"):
            with self.subTest(command=command):
                self.assertTrue(cycle.filtered_suite(dict(self.check, argv=command.split())))
