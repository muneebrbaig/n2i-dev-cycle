"""One ticket, several independently approved changes. No live reviewers."""
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_cycle
import cycle


class ScopeTest(unittest.TestCase):
    setUp = test_cycle.CycleTest.setUp
    call = test_cycle.CycleTest.call
    start = test_cycle.CycleTest.start
    append = test_cycle.CycleTest.append
    validate = test_cycle.CycleTest.validate
    reserve = test_cycle.CycleTest.reserve
    finish = test_cycle.CycleTest.finish

    def prepare(self, shared=False):
        self.start("high")
        self.finish(self.reserve("contract", "plan"), ["F01"])
        self.append("Finding F01 | open | Required | current: labels use blue ink")
        self.call("batch", stage="plan", cases={"F01": "specify blue ink"})
        self.finish(self.reserve("verify", "plan"), verdicts={"F01": "resolved"}, proof={"F01": "spec updated"})
        self.append("Finding F01 | open | Required | current: build the planned ink selection")
        self.plan = self.ledger.with_name("approved.txt")
        self.plan.write_text("F01 blue labels on printed parcels")
        self.spec = dict(plan=self.plan.name, pieces=[
            dict(id="inputs", work="parse labels", base="main", target="release"),
            dict(id="print", work="print labels", base="main", target="release")],
            owners={"F01": {"print": "printed labels use blue"}})
        if shared:
            self.spec["owners"]["F01"]["inputs"] = "parse blue"

    def split(self, **extra):
        before = self.ledger.read_bytes()
        spec = {**self.spec, **extra}
        dry = self.call("scopes", dry_run=True, **spec)
        self.assertEqual(before, self.ledger.read_bytes())
        decision = dict(**spec, digest=dry["digest"], approval="approve exact split", reason="build inputs")
        event = self.call("scopes", **decision)
        self.assertEqual(dry["digest"], event["digest"])
        self.assertTrue(self.ledger.read_bytes().startswith(before))
        after = self.ledger.read_bytes()
        self.assertEqual(event, self.call("scopes", **decision))
        self.assertEqual(after, self.ledger.read_bytes())

    def gate(self, *args):
        return subprocess.run([sys.executable, "-B", str(Path(cycle.__file__).with_name("review-gate.py")),
                               "--check-findings", str(self.ledger), *args], capture_output=True, text=True)

    def read_code(self, prove=False, ids=None):
        self.validate()
        slot = self.call("reserve", role="contract", assign=["F01"] if prove else [])
        token = slot["token"]
        if prove:
            name = self.call("status")["piece"] + ".txt"
            criterion = slot["brief"]["criteria"]["F01"]
            self.ledger.with_name(name).write_text(f"| F01 | resolved | checked {criterion} |")
            self.call("use", token=token, brief=slot["brief"])
            self.call("report", token=token, ids=[], evidence=name, fulfills=["F01"])
        else:
            self.finish(token, ids)
        self.finish(self.reserve("execution"))

    def advance(self):
        self.call("seal")
        self.call("activate", piece="print", approval="build printer")
        self.code.write_text("print('blue')")

    def test_initial_review_fulfills_obligation_without_fix_or_redispatch(self):
        self.prepare()
        self.split()
        self.read_code()
        self.assertEqual(self.gate().returncode, 0)
        self.assertNotEqual(self.gate("--due", "print").returncode, 0)
        self.assertNotEqual(self.gate("--closing", "#1").returncode, 0)
        self.advance()
        self.assertEqual(self.call("status")["stale"], ["unit"])
        self.read_code(prove=True)
        before = self.ledger.read_bytes()
        self.assertEqual(self.gate().returncode, 0)
        self.assertTrue(self.call("ready")["ready"])
        self.assertEqual(self.call("status")["spent"], 0)
        self.assertEqual(self.call("status", stage="plan")["spent"], 1)
        self.assertEqual(before, self.ledger.read_bytes())
        with self.assertRaises(ValueError):
            self.reserve()
        self.assertNotEqual(self.gate("--closing", "#1").returncode, 0)

    def test_clean_read_and_wrong_scope_cannot_supply_proof(self):
        self.prepare(shared=True)
        self.split()
        self.read_code(prove=True)
        self.advance()
        self.read_code()
        self.assertNotEqual(self.gate().returncode, 0)
        with self.assertRaises(ValueError):
            self.call("ready")
        with self.assertRaises(ValueError):
            self.call("activate", piece="inputs", approval="escape")

    def test_stale_or_changed_proof_fails(self):
        self.prepare(shared=True)
        self.split()
        self.read_code(prove=True)
        self.call("ready")
        self.code.write_text("color = 'red'")
        self.validate()
        with self.assertRaises(ValueError):
            self.call("ready")
        self.ledger.with_name("inputs.txt").write_text("clean")
        self.assertNotEqual(self.gate().returncode, 0)

    def test_clean_file_and_unassigned_proof_are_not_receipts(self):
        self.prepare()
        self.split()
        self.validate()
        token = self.reserve()
        self.call("use", token=token)
        for body in ("clean", "| F01 | resolved | all blue |"):
            self.ledger.with_name("result.txt").write_text(body)
            with self.assertRaises(ValueError):
                self.call("report", token=token, ids=[], evidence="result.txt", fulfills=["F01"])
        self.assertEqual(len(self.call("status")["pending"]), 1)

    def test_unchanged_fix_still_needs_delta_and_spending_is_per_piece(self):
        self.prepare()
        self.split()
        self.read_code(ids=["F02"])
        self.append("Finding F02 | open | Required | current: invalid input")
        self.call("batch", cases={"F02": "reject bad ink"})
        before = self.ledger.read_bytes()
        with self.assertRaises(ValueError):
            self.reserve("verify")
        self.assertEqual(before, self.ledger.read_bytes())
        self.code.write_text("reject('bad ink')")
        self.validate()
        slot = self.call("reserve", role="verify")
        self.call("use", token=slot["token"], brief=slot["brief"])
        self.ledger.with_name("fix.txt").write_text("F02: resolved — rejected")
        self.call("report", token=slot["token"], evidence="fix.txt", ids=[],
                  verdicts={"F02": "resolved"}, proof={"F02": "rejected"})
        self.assertEqual(self.call("status")["spent"], 1)
        self.advance()
        self.assertEqual(self.call("status")["spent"], 0)
        self.read_code(prove=True)
        self.call("seal")
        self.call("activate", piece="inputs", approval="return for feedback")
        self.assertEqual(self.call("status")["spent"], 1)
        with self.assertRaises(ValueError):
            self.reserve()

    def test_historical_correction_preserves_inventory_and_due_dates(self):
        self.prepare()
        self.append("Review IDs | F03\nFinding F03 | open | Required | later: host")
        self.append("Finding F03 | deferred | ticket #1, due release: host | user approved F03 turn 2")
        self.append("Finding F04 | open | FYI | old printer\nFinding F04 | noted | advisory | unchanged")
        self.read_code()
        self.append("Finding F01 | deferred | ticket #1, due print: blue | user approved F01 turn 3")
        self.assertNotEqual(self.gate().returncode, 0)
        self.split(inventory=["F04"])
        self.assertEqual(self.gate().returncode, 0)
        self.assertNotEqual(self.gate("--due", "print").returncode, 0)
        self.assertNotEqual(self.gate("--due", "release").returncode, 0)
        self.assertTrue(self.call("ready")["ready"])
        with self.assertRaises(ValueError):
            self.call("publish", approval="push", command="git push", target="release")
        self.ledger.write_text(self.ledger.read_text().replace("turn 3", "turn 8"))
        self.assertNotEqual(self.gate().returncode, 0)

    def test_reopen_does_not_cancel_invalid_deferral(self):
        self.prepare()
        self.append("Finding F01 | deferred | ticket #1, due print: blue | user approved F01 turn 3")
        self.append("Finding F01 | open | Required | later: moved")
        with self.assertRaises(ValueError):
            self.call("scopes", dry_run=True, **self.spec)
        self.assertNotEqual(self.gate().returncode, 0)

    def test_preview_binds_map_history_and_evidence(self):
        self.prepare()
        dry = self.call("scopes", dry_run=True, **self.spec)
        decision = dict(self.spec, approval="turn 3", reason="approved", digest=dry["digest"])
        for change in (dict(owners={}), dict(owners={"F01": {}}), dict(spent=0),
                       dict(owners={"F01": {"print": "other"}}), dict(owners={"F01": {"unknown": "x"}})):
            with self.assertRaises(ValueError):
                self.call("scopes", **{**decision, **change})
        self.plan.write_text("F01 changed")
        with self.assertRaises(ValueError):
            self.call("scopes", **decision)
        self.plan.unlink()
        with self.assertRaises(ValueError):
            self.call("scopes", **decision)
        self.plan.write_text("F01 blue labels on printed parcels")
        self.append("new decision")
        with self.assertRaises(ValueError):
            self.call("scopes", **decision)

    def test_no_moving_code_findings_or_pending_reviews(self):
        self.prepare()
        self.validate()
        token = self.reserve()
        with self.assertRaises(ValueError):
            self.call("scopes", dry_run=True, **self.spec)
        self.finish(token, ["F01"])
        self.append("Finding F01 | open | Required | current: wrong ink in parser")
        self.finish(self.reserve("execution"))
        self.append("Finding F01 | deferred | ticket #1, due print: later | user approved F01 turn 3")
        with self.assertRaises(ValueError):
            self.call("scopes", dry_run=True, **self.spec)
        self.assertNotEqual(self.gate().returncode, 0)

    def test_migration_requires_real_verdict_and_original_evidence(self):
        self.prepare(shared=True)
        self.validate()
        token = self.reserve()
        report = self.ledger.with_name("reader.txt")
        report.write_text("F01: open — blue is missing")
        self.call("use", token=token)
        self.call("report", token=token, evidence=report.name, ids=[])
        self.finish(self.reserve("execution"))
        with self.assertRaises(ValueError):
            self.call("scopes", dry_run=True, proofs={"F01": token}, **self.spec)
        self.split()
        self.assertNotEqual(self.gate().returncode, 0)
        with self.assertRaises(ValueError):
            self.call("ready")
        report.unlink()
        self.assertNotEqual(self.gate().returncode, 0)

    def test_preserve_historical_resolved_row_and_freeze(self):
        self.prepare(shared=True)
        self.validate()
        token = self.reserve()
        report = self.ledger.with_name("reader.txt")
        report.write_text("F01: resolved — ink parser returns blue")
        self.call("use", token=token)
        self.call("report", token=token, evidence=report.name, ids=[])
        self.finish(self.reserve("execution"))
        self.split(proofs={"F01": token})
        self.call("ready")
        self.assertNotEqual(self.gate("--due", "print").returncode, 0)
        report.write_text("F01: resolved — different")
        self.assertNotEqual(self.gate().returncode, 0)

    def test_cannot_register_uncertain_legacy_or_active_stop(self):
        self.prepare()
        self.call("stop", reason="unresolved")
        with self.assertRaises(ValueError):
            self.call("scopes", dry_run=True, **self.spec)
        self.assertTrue(self.call("status")["stopped"])

    def test_deferral_due_on_either_milestone_and_after_archive(self):
        self.prepare()
        self.append("Review IDs | F09\nFinding F09 | open | Required | later: printer")
        self.append("Finding F09 | deferred | ticket #8, due launch or beta: printer | user approved F09 turn 2")
        self.split(milestones={"F09": ["launch", "beta"]})
        self.read_code()
        for due in ("launch", "beta", "launch or beta"):
            self.assertNotEqual(self.gate("--due", due).returncode, 0)
        self.assertEqual(self.gate("--closing", "#8").returncode, 1)
        self.assertEqual(self.gate().returncode, 0)
        self.complete_ticket()
        self.assertEqual(self.gate("--closing", "#1").returncode, 0)
        self.append("Phase 9: completed 2000-01-01 | none")
        archive = self.ledger.parent / "archive"
        archive.mkdir()
        self.ledger.rename(archive / "progress.labels.md")
        self.append("# unrelated\nReview IDs | none")
        self.assertEqual(self.gate().returncode, 0)
        self.assertNotEqual(self.gate("--due", "beta").returncode, 0)
        self.assertNotEqual(self.gate("--closing", "#8").returncode, 0)

    def complete_ticket(self):
        with patch.object(cycle, "git", side_effect=self.clean):
            self.advance()
            self.read_code(prove=True)
            self.call("seal")
        for piece in ("inputs", "print"):
            self.call("merged", head=self.base, piece=piece, target="release", evidence="checked published head")

    def clean(self, root, *args):
        return b"" if args[0] == "status" else self.real_git(root, *args)

    real_git = staticmethod(cycle.git)

    def test_all_merges_required_for_closure_and_retention(self):
        self.prepare()
        self.split()
        self.read_code()
        with self.assertRaises(ValueError):
            self.call("merged", head=self.base, piece="inputs", target="release", evidence="premature")
        self.assertNotEqual(self.gate("--closing", "#1").returncode, 0)
        self.complete_ticket()
        self.assertEqual(self.gate("--closing", "#1").returncode, 0)
        self.append("Phase 9: completed 2000-01-01 | none")
        self.assertFalse(cycle.GATE["check_findings"](self.ledger, archive=True))

    def test_publication_is_bound_to_exact_scope_command_and_target(self):
        self.prepare()
        self.split()
        self.read_code()
        command = "gh pr create --base release"
        with patch.object(cycle, "git", side_effect=self.clean), patch.object(cycle, "scan_secrets", return_value=[]):
            for target, cmd in (("other", command), ("release", "gh pr create --base other")):
                with self.assertRaises(ValueError):
                    self.call("publish", command=cmd, approval="publish", target=target)
            grant = self.call("publish", command=command, approval="publish", target="release")
            self.assertEqual(grant["target"], "release")
            self.append("Review IDs | F03\nFinding F03 | open | Required | later: host")
            self.append("Finding F03 | deferred | ticket #1, due release: host | user approved F03 turn 2")
            with self.assertRaises(ValueError):
                self.call("ship", command=command, token=grant["token"])

    def test_every_way_to_open_a_pr_needs_the_approved_target(self):
        matches = cycle.scopes.target_matches
        for command in ("gh pr new --fill", "gh pr -R acme/parcels create --fill", "glab mr new --fill",
                        "glab mr -R acme/parcels create", "gh pr create; echo done", "bash -c 'gh pr new --fill'",
                        "git push origin work && gh pr new --fill", "gh pr new --base other"):
            with self.subTest(command=command):
                self.assertFalse(matches(command, "release"))
        for command in ("gh pr new --base release", "gh pr -R acme/parcels create -B release",
                        "glab mr new --target-branch=release", "git push origin work", "git push origin fix-gh-labels"):
            with self.subTest(command=command):
                self.assertTrue(matches(command, "release"))

    def test_unreadable_finished_ledger_only_blocks_publication(self):
        self.append("Cycle | {broken\nPhase 9: completed 2000-01-01 | none")
        event = dict(tool_name="Bash", cwd=str(self.ledger.parent.parent))
        cycle.GATE["before_tool"](dict(event, tool_input=dict(command="ls")))
        with self.assertRaises(ValueError):
            cycle.GATE["before_tool"](dict(event, tool_input=dict(command="git push origin work")))

    def test_reject_interrupted_review_and_migration_over_open_defects(self):
        self.prepare()
        self.read_code(ids=["F03"])
        self.append("Finding F03 | open | Required | current: parser rejects blue")
        with self.assertRaises(ValueError):
            self.call("scopes", dry_run=True, **self.spec)
        self.call("batch", cases={"F03": "accept blue", "F01": "ink"})
        with self.assertRaises(ValueError):
            self.call("scopes", dry_run=True, **self.spec)
        self.assertEqual(self.call("status")["spent"], 1)

    def test_same_candidate_cannot_get_another_discovery_by_switching(self):
        self.prepare()
        self.split()
        self.read_code()
        self.call("seal")
        self.call("activate", piece="print", approval="next")
        self.validate()
        with self.assertRaises(ValueError):
            self.reserve()

    def test_registration_before_first_standard_review(self):
        self.prepare()
        self.ledger.write_text("# new parcel\n")
        self.start()
        self.split(owners={})
        self.validate()
        self.finish(self.reserve())
        self.assertTrue(self.call("ready")["ready"])

    def test_review_evidence_file_cannot_be_reassigned_to_a_sibling(self):
        self.prepare(shared=True)
        self.split()
        self.read_code(prove=True)
        self.advance()
        self.validate()
        slot = self.call("reserve", role="contract", assign=["F01"])
        token = slot["token"]
        self.call("use", token=token, brief=slot["brief"])
        with self.assertRaises(ValueError):
            self.call("report", token=token, ids=[], evidence="inputs.txt", fulfills=["F01"])

    def test_scoped_report_without_verdict_cannot_clear_or_consume(self):
        self.prepare(shared=True)
        self.split()
        self.validate()
        slot = self.call("reserve", role="contract", assign=["F01"])
        token = slot["token"]
        self.call("use", token=token, brief=slot["brief"])
        for text in ("clean", "F01: partial — parser only", "F02: resolved — blue"):
            self.ledger.with_name("review.txt").write_text(text)
            with self.assertRaises(ValueError):
                self.call("report", token=token, ids=[], evidence="review.txt", fulfills=["F01"])
        self.assertEqual(self.call("status")["pending"][0]["token"], token)
        self.assertNotEqual(self.gate().returncode, 0)

    def test_no_silent_loss_of_ticket_due_points_at_handover(self):
        self.prepare()
        self.append("Review IDs | F08\nFinding F08 | open | Required | later: paper")
        self.append("Finding F08 | deferred | ticket #8, due print: paper | user approved F08 turn 2")
        self.split()
        self.read_code()
        self.advance()
        self.read_code(prove=True)
        self.assertNotEqual(self.gate().returncode, 0)
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_sealed_stage_cannot_gain_a_fresh_permission_by_reactivation(self):
        self.prepare()
        self.split()
        self.read_code()
        self.call("extend", stage="code", kind="blind", ids=[], approval="one read", reason="check")
        self.call("seal")
        self.call("activate", piece="inputs", approval="return")
        with self.assertRaises(ValueError):
            self.reserve("blind")
        with self.assertRaises(ValueError):
            self.call("extend", stage="code", kind="blind", ids=[], approval="one read", reason="again")

    def test_only_an_approved_gap_can_supply_a_missing_obligation(self):
        self.prepare(shared=True)
        self.split()
        self.read_code()
        with self.assertRaises(ValueError):
            self.reserve("gap")
        with self.assertRaises(ValueError):
            self.call("extend", kind="gap", ids=[], approval="missing", reason="no parser proof")
        self.call("extend", kind="gap", ids=["F01"], approval="missing", reason="no parser proof")
        token = self.reserve("gap")
        self.call("use", token=token, brief=self.call("status")["pending"][0]["brief"])
        self.ledger.with_name("gap.txt").write_text("F01: resolved — parser returned blue")
        self.call("report", token=token, ids=[], evidence="gap.txt", fulfills=["F01"])
        self.assertTrue(self.call("ready")["ready"])
        self.assertEqual(self.call("status")["spent"], 0)
        with self.assertRaises(ValueError):
            self.reserve("gap")

    def test_cannot_archive_incomplete_scoped_work(self):
        self.prepare()
        self.split()
        self.read_code()
        self.append("Phase 9: completed 2000-01-01 | none")
        self.assertFalse(cycle.GATE["completed"](self.ledger))
        self.assertNotEqual(self.gate().returncode, 0)
        self.assertTrue(cycle.GATE["check_findings"](self.ledger, archive=True))

    def test_budget_and_checks_cannot_be_reset_by_amendment(self):
        self.prepare()
        self.split()
        self.read_code()
        self.advance()
        with self.assertRaises(ValueError):
            self.call("amend", approval="turn 5", reason="change", base="other")
        with self.assertRaises(ValueError):
            self.call("amend", approval="turn 6", reason="change", checks=[])
        with self.assertRaises(ValueError):
            self.call("amend", approval="turn 7", reason="change", spent=0)
        with self.assertRaises(ValueError):
            self.call("run", piece="inputs", name="unit")

    def test_no_reassignment_of_author_found_code_defect(self):
        self.prepare()
        self.append("Phase 4: parser implemented")
        self.append("Review IDs | F02\nFinding F02 | open | Required | current: blue is dropped")
        self.plan.write_text("F01 blue labels. F02 preserve ink during printing.")
        self.spec["owners"]["F02"] = {"print": "keep the ink"}
        with self.assertRaises(ValueError):
            self.call("scopes", dry_run=True, **self.spec)

    def test_merge_rechecks_target_due_points_and_sealed_head(self):
        self.prepare()
        self.split()
        self.read_code()
        with patch.object(cycle, "git", side_effect=self.clean):
            self.call("seal")
        with self.assertRaises(ValueError):
            self.call("merged", piece="inputs", head="b" * 40, target="release", evidence="wrong head")
        self.append("Review IDs | F09\nFinding F09 | open | Required | later: paper")
        self.append("Finding F09 | deferred | ticket #8, due release: paper | user approved F09 turn 2")
        with self.assertRaises(ValueError):
            self.call("merged", piece="inputs", head=self.base, target="release", evidence="paper still due")

    def test_scoped_publication_distinguishes_target_from_description(self):
        self.prepare()
        self.split()
        self.read_code()
        with patch.object(cycle, "git", side_effect=self.clean), patch.object(cycle, "scan_secrets", return_value=[]):
            for command in ("gh pr create --base=other", "glab mr create -b other", "gh pr create"):
                with self.assertRaises(ValueError):
                    self.call("publish", command=command, target="release", approval="publish")
            grant = self.call("publish", command="gh pr create -B release -b notes",
                              target="release", approval="publish")
            self.assertEqual(grant["target"], "release")

    def test_legacy_import_cannot_turn_a_prior_code_issue_into_planned_work(self):
        self.prepare()
        self.ledger.write_text("# old parcel\nReview IDs | F01\nFinding F01 | open | Required | current: ink lost\n")
        self.start(reconciled="earlier printer review", spent=1, covered=["code"])
        with self.assertRaises(ValueError):
            self.call("scopes", dry_run=True, **self.spec)
        self.assertEqual(self.call("status")["spent"], 1)

    def test_no_candidate_drift_under_a_previous_obligation_receipt(self):
        self.prepare(shared=True)
        self.split()
        self.read_code(prove=True)
        self.code.write_text("color = 'purple'")
        self.validate()
        self.call("extend", kind="blind", ids=[], approval="another read", reason="changed ink")
        self.finish(self.reserve("blind"))
        self.assertNotEqual(self.gate().returncode, 0)
        with self.assertRaises(ValueError):
            self.call("ready")

    supplier = {"F01": dict(ticket="#842", due="supply", criterion="confirm blue stock")}

    def receipt(self):
        file = self.ledger.with_name("supplier.txt")
        file.write_text("Independent review | #842 | supply | revision-7 | inspector\n"
                        "confirm blue stock\nF01: resolved — checked the signed stock count")
        return file

    def approved_change(self, action, approval, **spec):
        before = self.ledger.read_bytes()
        dry = self.call(action, dry_run=True, **spec)
        self.assertEqual(before, self.ledger.read_bytes())
        request = dict(**spec, approval=approval, reason="reviewed", digest=dry["digest"])
        event = self.call(action, **request)
        after = self.ledger.read_bytes()
        self.assertTrue(after.startswith(before))
        self.assertEqual(event, self.call(action, **request))
        self.assertEqual(after, self.ledger.read_bytes())
        return event

    def test_external_and_local_proofs_are_independent(self):
        self.prepare(shared=True)
        self.split(external=self.supplier)
        self.read_code(prove=True)
        self.call("ready")
        self.assertNotEqual(self.gate("--due", "supply").returncode, 0)
        with self.assertRaises(ValueError):
            self.call("ready", due=["supply"])
        self.approved_change("resolve-external", "stock checked", id="F01", evidence=self.receipt().name)
        self.assertEqual(self.gate("--due", "supply").returncode, 0)
        self.assertNotEqual(self.gate("--due", "print").returncode, 0)
        self.assertEqual(self.call("status")["external"], {})
        self.assertEqual(self.call("status")["spent"], 0)
        self.ledger.with_name("supplier.txt").write_text("replaced")
        self.assertNotEqual(self.gate().returncode, 0)

    def test_external_proof_after_all_merges_and_before_archive(self):
        self.prepare()
        self.split(external=self.supplier)
        self.read_code()
        self.complete_ticket()
        self.assertNotEqual(self.gate("--closing", "#1").returncode, 0)
        self.assertNotEqual(self.gate("--closing", "#842").returncode, 0)
        self.approved_change("resolve-external", "confirm", id="F01", evidence=self.receipt().name)
        self.assertEqual(self.gate("--closing", "#1").returncode, 0)
        self.append("Phase 9: completed 2000-01-01 | none")
        self.assertFalse(cycle.GATE["check_findings"](self.ledger, archive=True))

    def test_bad_external_proof_cannot_clear_a_share(self):
        self.prepare()
        for external in ({"F02": self.supplier["F01"]}, {"F01": {"due": "supply"}}, {"F01": {}}):
            with self.assertRaises(ValueError):
                self.call("scopes", dry_run=True, **self.spec, external=external)
        self.split(external=self.supplier)
        f = self.receipt()
        original = f.read_text()
        args = dict(id="F01", evidence=f.name)
        dry = self.call("resolve-external", dry_run=True, **args)
        for old, new in (("F01", "F02"), ("resolved", "partial"), ("inspector", "self"),
                         ("#842", "#9"), ("supply", "packing"), ("blue", "red")):
            f.write_text(original.replace(old, new))
            with self.assertRaises(ValueError):
                self.call("resolve-external", dry_run=True, **args)
        f.write_text(original.replace("signed", "current"))
        with self.assertRaises(ValueError):
            self.call("resolve-external", **args, approval="changed", reason="new", digest=dry["digest"])
        self.assertIn("F01", self.call("status")["external"])

    def test_external_deadline_checked_on_publication_and_merge(self):
        self.prepare()
        self.split(external=self.supplier)
        self.read_code()
        with patch.object(cycle, "git", side_effect=self.clean), patch.object(cycle, "scan_secrets", return_value=[]):
            with self.assertRaises(ValueError):
                self.call("publish", command="git push", target="release", approval="push", due=["supply"])
            self.call("seal")
        with self.assertRaises(ValueError):
            self.call("merged", head=self.base, piece="inputs", target="release", evidence="verified", due=["supply"])

    def test_aliases_are_listed_and_checked_until_resolution(self):
        self.prepare()
        self.append("Review IDs | F08\nFinding F08 | open | Required | later: stock")
        self.append("Finding F08 | deferred | ticket #842, due first handoff: ink | user approved F08 turn 2")
        self.split(milestones={"F08": ["beta", "launch"]})
        self.read_code()
        self.assertIn("launch", self.gate().stdout)
        for due in ("beta", "launch", "first handoff"):
            with self.assertRaises(ValueError):
                self.call("ready", due=[due])
        self.append("Finding F08 | open | Required | later: check delivery")
        self.append("Finding F08 | rejected | inventory accurate | signed count matches")
        for due in ("beta", "launch", "first handoff"):
            self.assertEqual(self.gate("--due", due).returncode, 0)
            self.call("ready", due=[due])

    def test_archived_alias_blocks_active_piece_without_explicit_due(self):
        self.prepare()
        self.append("Review IDs | F08\nFinding F08 | open | Required | later: stock")
        self.append("Finding F08 | deferred | ticket #842, due first handoff: ink | user approved F08 turn 2")
        self.split(milestones={"F08": ["handoff", "launch"]})
        self.read_code()
        self.complete_ticket()
        self.append("Phase 9: completed 2000-01-01 | none")
        archive = self.ledger.parent / "archive"
        archive.mkdir()
        self.ledger.rename(archive / "progress.parcel.md")
        self.ledger.write_text("# another ticket\n")
        self.start()
        self.spec["pieces"][0]["id"] = "handoff"
        self.split(owners={})
        self.validate()
        self.finish(self.reserve())
        self.assertNotEqual(self.gate().returncode, 0)
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_merged_uses_sealed_scope_without_active_worktree(self):
        self.prepare()
        self.split()
        self.read_code()
        with patch.object(cycle, "git", side_effect=self.clean):
            self.advance()
        with patch.object(cycle, "snapshot", side_effect=AssertionError("unrelated checkout")):
            self.call("merged", head=self.base, piece="inputs", target="release", evidence="checked")
        self.assertEqual(self.call("status")["merged"], ["inputs"])
        self.assertEqual(self.call("status")["piece"], "print")
        self.assertNotEqual(self.gate().returncode, 0)

    def test_merge_isolation_preserves_due_shares_and_current_blockers(self):
        self.prepare()
        self.split()
        self.read_code()
        with patch.object(cycle, "git", side_effect=self.clean):
            self.advance()
        args = dict(head=self.base, piece="inputs", target="release", evidence="checked")
        with self.assertRaises(ValueError):
            self.call("merged", **args, due=["print"])
        self.append("Review IDs | F02\nFinding F02 | open | Critical | missing ink")
        with self.assertRaises(ValueError):
            self.call("merged", **args)

    def test_pause_return_and_resume_without_extra_review(self):
        self.prepare()
        self.split()
        self.read_code()
        original = self.code.read_bytes()
        self.advance()
        self.validate()
        paused = self.code.read_bytes()
        self.call("pause", reason="feedback on inputs")
        self.assertEqual(self.call("status")["paused"], ["print"])
        with self.assertRaises(ValueError):
            self.call("ready")
        self.code.write_bytes(original)
        self.call("activate", piece="inputs", approval="handle feedback")
        self.call("ready")
        with self.assertRaises(ValueError):
            self.reserve()
        self.call("seal")
        with self.assertRaises(ValueError):
            self.call("activate", piece="print", approval="restore")
        self.code.write_bytes(paused)
        self.call("activate", piece="print", approval="restore")
        status = self.call("status")
        self.assertEqual((status["paused"], status["stale"], status["spent"]), ([], [], 0))
        self.assertIn("F01", status["remaining"]["print"])

    def test_pause_refuses_pending_stopped_or_unverified_work(self):
        self.prepare()
        self.split()
        self.read_code()
        self.advance()
        self.validate()
        token = self.reserve()
        with self.assertRaises(ValueError):
            self.call("pause", reason="reader pending")
        self.finish(token, ["F02"])
        self.finish(self.reserve("execution"))
        self.append("Finding F02 | open | Required | current: missing page")
        self.call("batch", cases={"F02": "print all pages"})
        with self.assertRaises(ValueError):
            self.call("pause", reason="batch pending")
        self.call("stop", reason="printer unavailable")
        with self.assertRaises(ValueError):
            self.call("pause", reason="stopped")
        self.assertEqual(self.call("status")["spent"], 1)

    def test_changed_predecessor_invalidates_paused_proof_and_checks(self):
        self.prepare()
        self.split()
        self.read_code()
        self.advance()
        self.read_code(prove=True)
        paused = self.code.read_bytes()
        self.call("pause", reason="input correction")
        self.code.write_text("color = 'navy'")
        self.call("activate", piece="inputs", approval="handle correction")
        self.validate()
        self.call("extend", kind="blind", ids=[], approval="fresh read", reason="changed ink")
        self.finish(self.reserve("blind"))
        self.call("seal")
        self.code.write_bytes(paused)
        self.call("activate", piece="print", approval="restore")
        status = self.call("status")
        self.assertEqual(status["stale"], ["unit"])
        self.assertIn("F01", status["remaining"]["print"])
        self.validate()
        with self.assertRaises(ValueError):
            self.call("ready")
        with self.assertRaises(ValueError):
            self.reserve()
        self.call("extend", kind="gap", ids=["F01"], approval="consumer", reason="changed input")
        token = self.reserve("gap")
        self.ledger.with_name("consumer.txt").write_text("F01: resolved — checked new ink")
        self.call("use", token=token, brief=self.call("status")["pending"][0]["brief"])
        self.call("report", token=token, evidence="consumer.txt", fulfills=["F01"], ids=[])
        self.call("ready")

    def revision(self):
        plan = self.ledger.with_name("more.txt")
        plan.write_text("F01 parse the label, then check blue on paper")
        return dict(plan=plan.name, after="inputs",
                    add=dict(id="paper", work="check paper", base="main", target="release"),
                    split={"F01": {"keep": "parse blue", "add": "verify blue on paper"}})

    def test_split_appends_one_approved_change_and_preserves_budgets(self):
        self.prepare(shared=True)
        self.split()
        self.approved_change("revise-scopes", "larger job", **self.revision())
        status = self.call("status")
        self.assertEqual(list(status["remaining"]), ["inputs", "paper", "print"])
        self.assertIn("F01", status["remaining"]["inputs"])
        self.assertEqual(self.call("status", stage="plan")["spent"], 1)
        self.read_code(prove=True)
        self.call("seal")
        with self.assertRaises(ValueError):
            self.call("activate", piece="print", approval="skip")
        self.call("activate", piece="paper", approval="new build")
        self.assertEqual(self.call("status")["spent"], 0)
        self.assertEqual(self.call("status")["remaining"]["paper"], {"F01": "verify blue on paper"})
        self.ledger.with_name("more.txt").write_text("changed")
        self.assertNotEqual(self.gate().returncode, 0)

    def test_expansion_does_not_change_sealed_work_or_its_checks(self):
        self.prepare()
        self.split()
        self.read_code()
        self.advance()
        self.read_code(prove=True)
        self.call("seal")
        spec = self.revision()
        spec.update(after="print", split={})
        self.approved_change("revise-scopes", "extra work", **spec)
        self.assertEqual(self.call("status")["sealed"], ["inputs", "print"])
        self.assertNotEqual(self.gate("--closing", "#1").returncode, 0)

    def test_amendment_refuses_renames_budget_resets_and_modified_approval(self):
        self.prepare(shared=True)
        self.split()
        spec = self.revision()
        dry = self.call("revise-scopes", dry_run=True, **spec)
        for bad in (dict(spent=0), dict(add=dict(spec["add"], id="IN-PUTS")),
                    dict(split={"F01": {"add": "later"}}), dict(split={"F99": spec["split"]["F01"]})):
            with self.assertRaises(ValueError):
                self.call("revise-scopes", dry_run=True, **{**spec, **bad})
        with self.assertRaises(ValueError):
            self.call("revise-scopes", **spec, approval="approve exact split", reason="again", digest=dry["digest"])
        self.append("Phase 3: changed decision")
        with self.assertRaises(ValueError):
            self.call("revise-scopes", **spec, approval="new", reason="later", digest=dry["digest"])
        self.read_code(prove=True)
        with self.assertRaises(ValueError):
            self.call("revise-scopes", dry_run=True, **spec)

    def test_scoped_amendment_to_checks_stays_local(self):
        self.prepare()
        self.split()
        self.call("amend", approval="extra", reason="input checks", checks=[self.check, dict(self.check, name="extra")])
        self.read_code_after_extra()
        self.advance()
        self.assertEqual(self.call("status")["stale"], ["unit"])
        with self.assertRaises(ValueError):
            self.call("run", name="extra")

    def read_code_after_extra(self):
        self.call("run", name="extra")
        self.read_code()

    def test_v1_replay_can_resume_pending_reader_and_keep_existing_mapping(self):
        self.prepare()
        self.split()
        self.validate()
        token = self.reserve()
        before = self.ledger.read_bytes()
        events = cycle.read_events(before.decode())
        registration = next(e for e in events if e["action"] == "scopes")
        self.assertEqual(registration["version"], 1)
        self.assertNotIn("external", registration["spec"])
        self.assertEqual(self.call("status")["pending"][0]["token"], token)
        self.assertEqual(before, self.ledger.read_bytes())
        self.finish(token)
        with self.assertRaises(ValueError):
            self.call("pause", reason="one reader still missing")
        self.finish(self.reserve("execution"))
        self.call("ready")
        self.assertTrue(self.ledger.read_bytes().startswith(before))

    def test_unscoped_due_enforced_on_ready_and_on_grant_consumption(self):
        self.start()
        self.validate()
        self.finish(self.reserve())
        with patch.object(cycle, "git", side_effect=self.clean), patch.object(cycle, "scan_secrets", return_value=[]):
            grant = self.call("publish", command="git push", approval="one", due=["beta"])
            self.append("Review IDs | F02\nFinding F02 | open | Required | later: ink")
            self.append("Finding F02 | deferred | ticket #8, due beta: ink | user approved F02 turn 2")
            self.call("ready")
            for args in (dict(due=["beta"]), dict(due="beta")):
                with self.assertRaises(ValueError):
                    self.call("ready", **args)
            with self.assertRaises(ValueError):
                self.call("ship", command="git push", token=grant["token"])

    def test_base_change_needs_reconciliation_and_retires_old_grants(self):
        self.prepare()
        self.split()
        self.read_code()
        self.advance()
        self.read_code(prove=True)
        with patch.object(cycle, "git", side_effect=self.clean), patch.object(cycle, "scan_secrets", return_value=[]):
            grant = self.call("publish", approval="publish", command="git push", target="release")
        self.call("pause", reason="review base")
        self.base = "c" * 40
        with self.assertRaises(ValueError):
            self.call("activate", piece="print", approval="restore")
        self.call("activate", piece="print", approval="restore", reconciled="compared the changed fork")
        self.assertTrue(self.call("status")["needs_read"])
        self.assertEqual(self.call("status")["stale"], ["unit"])
        self.assertIn("F01", self.call("status")["remaining"]["print"])
        self.validate()
        with self.assertRaises(ValueError):
            self.call("ship", token=grant["token"], command="git push")

    def test_stale_sealed_successor_cannot_merge_during_or_after_upstream_edit(self):
        self.prepare()
        self.split()
        self.read_code()
        with patch.object(cycle, "git", side_effect=self.clean):
            self.advance()
            self.read_code(prove=True)
            self.call("seal")
            self.call("activate", piece="inputs", approval="feedback")
            args = dict(piece="print", head=self.base, target="release", evidence="confirmed")
            with self.assertRaises(ValueError):
                self.call("merged", **args)
            self.code.write_text("color = 'navy'")
            self.validate()
            self.call("extend", kind="blind", ids=[], approval="fresh", reason="change")
            self.finish(self.reserve("blind"))
            self.call("seal")
            with self.assertRaises(ValueError):
                self.call("merged", **args)
        self.assertIn("F01", self.call("status")["remaining"]["print"])

    def test_amendment_cannot_dilute_or_move_work_or_duplicate_an_existing_pr(self):
        self.prepare(shared=True)
        self.split()
        spec = self.revision()
        for bad in (dict(split={"F01": dict(keep="omit check", add="do it later")}),
                    dict(add=dict(spec["add"], work="parse labels")),
                    dict(split={"F01": dict(keep="parse blue", add="parse blue")})):
            with self.assertRaises(ValueError):
                self.call("revise-scopes", **{**spec, **bad}, dry_run=True)
        self.read_code(prove=True, ids=None)
        self.append("Review IDs | F09\nFinding F09 | open | Required | current: blue rejected")
        with self.assertRaises(ValueError):
            self.call("revise-scopes", **dict(spec, after="print", split={}), dry_run=True)

    def test_cannot_reuse_external_report_as_local_proof(self):
        self.prepare(shared=True)
        self.split(external=self.supplier)
        report = self.receipt()
        self.approved_change("resolve-external", "checked", id="F01", evidence=report.name)
        self.validate()
        slot = self.call("reserve", role="contract", assign=["F01"])
        token = slot["token"]
        self.call("use", token=token, brief=slot["brief"])
        for name in (report.name, "./" + report.name, "copied.txt"):
            self.ledger.with_name("copied.txt").write_bytes(report.read_bytes())
            with self.assertRaises(ValueError):
                self.call("report", token=token, evidence=name, ids=[], fulfills=["F01"])

    def test_pause_refuses_in_flight_validation(self):
        self.prepare()
        self.split()
        self.append('Cycle | {"action":"run","piece":"inputs","name":"unit","exit":null}')
        with self.assertRaises(ValueError):
            self.call("pause", reason="feedback")

    def palette(self):
        self.prepare(shared=True)
        self.append("Review IDs | F02 F03")
        for key, color in (("F02", "red"), ("F03", "green")):
            self.append(f"Finding {key} | open | Required | current: parse {color}")
            self.spec["owners"][key] = {"inputs": "parse " + color}
        self.plan.write_text("F01 blue F02 red F03 green")
        self.split()
        self.read_code()
        self.call("extend", kind="gap", ids=["F01", "F02", "F03"], approval="colors", reason="missing proofs")
        return self.call("reserve", role="gap")

    def colors(self, slot, last="partial"):
        report = self.ledger.with_name("colors.txt")
        report.write_text("F01: resolved — blue matched\nF02: resolved — red matched\n"
                          f"F03: {last} — checked green")
        self.call("use", token=slot["token"], brief=slot.get("brief"))
        return self.call("report", token=slot["token"], evidence=report.name, ids=[])

    def test_policy_mixed_verdicts_stop_and_preserve_credits(self):
        slot = self.palette()
        result = self.colors(slot)
        self.assertEqual(result["fulfills"], ["F01", "F02"])
        state = self.call("status")
        self.assertEqual(state["remaining"]["inputs"], {"F03": "parse green"})
        self.assertEqual(state["active"], ["F03"])
        self.assertTrue(state["stopped"])
        self.assertEqual(state["spent"], 0)
        self.assertNotEqual(self.gate().returncode, 0)
        self.ledger.with_name("colors.txt").write_text("changed")
        with self.assertRaises(ValueError):
            self.call("status")

    def test_policy_frozen_assignment_no_cherry_picking_or_reuse(self):
        slot = self.palette()
        self.assertEqual(slot["brief"]["criteria"]["F03"], "parse green")
        with self.assertRaises(ValueError):
            self.call("use", token=slot["token"], brief=dict(slot["brief"], criteria={"F01": "ignore red"}))
        self.call("use", token=slot["token"], brief=slot["brief"])
        report = self.ledger.with_name("incomplete.txt")
        for extra in ("", "\nF03: regressed — green absent", "\nF04: resolved — extra"):
            report.write_text("F01: resolved — blue\nF02: resolved — red" + extra)
            with self.assertRaises(ValueError):
                self.call("report", token=slot["token"], evidence=report.name, ids=[], fulfills=["F01"])
        self.assertEqual(len(self.call("status")["pending"]), 1)

    def correction(self):
        self.colors(self.palette())
        self.call("extend", kind="resume", approval="resume", ids=["F03"], reason="fix green")
        self.call("resume")
        with self.assertRaises(ValueError):
            self.call("extend", kind="gap", ids=["F03"], approval="repeat", reason="read again")
        self.call("batch", cases={"F03": "green must parse"})
        with self.assertRaises(ValueError):
            self.reserve("verify")
        self.code.write_text("colors = ['blue', 'red', 'green']")
        self.validate()

    def test_policy_delta_requires_independent_impact_confirmation(self):
        self.correction()
        impact = {"F01": "blue unchanged", "F02": "red unchanged"}
        slot = self.call("reserve", role="verify", unchanged=impact, changes="labels.py green case")
        self.call("use", token=slot["token"], brief=slot["brief"])
        file = self.ledger.with_name("delta.txt")
        args = dict(token=slot["token"], evidence=file.name, ids=[], verdicts={"F03": "resolved"},
                    proof={"F03": "green parsed"})
        file.write_text("F03: resolved — green parsed")
        with self.assertRaises(ValueError):
            self.call("report", **args)
        file.write_text("F03: resolved — green parsed\nUnchanged F01: traced blue\nUnchanged F02: traced red")
        self.call("report", **args)
        self.assertEqual(self.call("status")["spent"], 1)
        self.assertEqual(self.gate().returncode, 0)
        self.call("ready")

    def test_policy_delta_defaults_to_rechecking_prior_proof(self):
        self.correction()
        with self.assertRaises(ValueError):
            self.call("reserve", role="verify", unchanged={"F03": "skip"}, changes="labels.py")
        slot = self.call("reserve", role="verify")
        self.assertEqual(set(slot["brief"]["criteria"]), {"F01", "F02", "F03"})
        self.call("use", token=slot["token"], brief=slot["brief"])
        file = self.ledger.with_name("delta.txt")
        file.write_text("F01: regressed — blue lost\nF02: resolved — red ok\nF03: resolved — green ok")
        self.call("report", token=slot["token"], evidence=file.name, ids=[],
                  verdicts={"F03": "resolved"}, proof={"F03": "green parsed"})
        state = self.call("status")
        self.assertEqual(state["active"], ["F01"])
        self.assertTrue(state["stopped"])
        self.assertEqual(state["spent"], 1)
        with self.assertRaises(ValueError):
            self.call("ready")

    def test_policy_changed_candidate_cannot_use_initial_gap(self):
        self.prepare(shared=True)
        self.split()
        self.read_code()
        self.code.write_text("color = 'fixed'")
        self.validate()
        with self.assertRaises(ValueError):
            self.call("extend", kind="gap", ids=["F01"], approval="repeat", reason="changed")

    def test_policy_strict_points_and_archived_legacy_behavior(self):
        self.prepare()
        self.append("Review IDs | F08\nFinding F08 | open | Required | later: stock")
        self.append("Finding F08 | deferred | ticket #842, due beta or launch: ink | user approved F08 turn 2")
        for bad in (dict(points=["beta"], triggers={}), dict(points=["beta"], triggers={"F08": ["btea"]}),
                    dict(points=["beta", "be-ta"], triggers={"F08": ["beta"]})):
            with self.assertRaises(ValueError):
                self.call("scopes", **self.spec, deadlines=bad, dry_run=True)
        self.split(deadlines=dict(points=["beta", "launch"], triggers={"F08": ["beta", "launch"]}))
        self.read_code()
        for point in ("beta", "launch", "btea", "beta or launch"):
            self.assertNotEqual(self.gate("--due", point).returncode, 0)
            with self.assertRaises(ValueError):
                self.call("ready", due=[point])
        self.append("Finding F08 | open | Required | later: ink available")
        self.append("Finding F08 | rejected | stock confirmed | signed receipt")
        for point in ("beta", "launch"):
            self.call("ready", due=[point])
            self.assertEqual(self.gate("--due", point).returncode, 0)
        self.assertNotEqual(self.gate("--due", "btea").returncode, 0)

    def test_policy_optional_milestones_cannot_be_registered(self):
        self.prepare()
        self.append("Review IDs | F08\nFinding F08 | open | Optional | ink")
        self.append("Finding F08 | deferred | ticket #8 | user approved later")
        with self.assertRaises(ValueError):
            self.call("scopes", **self.spec, milestones={"F08": ["launch"]}, dry_run=True)

    def test_policy_redistribution_requires_exact_coverage(self):
        self.prepare(shared=True)
        self.spec["owners"]["F01"]["inputs"] = "read blue and print blue"
        self.split()
        spec = self.revision()
        part = dict(original="read blue and print blue", keep="read blue", add="print blue",
                    coverage=[["read blue", "keep"], ["and print blue", "add"]])
        for bad in (dict(original="smaller"), dict(coverage=[["read blue", "keep"]]),
                    dict(coverage=[["read blue and print blue", "add"]])):
            with self.assertRaises(ValueError):
                self.call("revise-scopes", **dict(spec, split={"F01": dict(part, **bad)}), dry_run=True)
        self.approved_change("revise-scopes", "redistribute", **dict(spec, split={"F01": part}))
        state = self.call("status")["remaining"]
        self.assertEqual(state["inputs"]["F01"], "read blue")
        self.assertEqual(state["paper"]["F01"], "print blue")
        self.assertEqual(self.call("status", stage="plan")["spent"], 1)
        self.assertNotEqual(self.gate("--due", "paper").returncode, 0)
        self.read_code(prove=True)
        self.call("ready")
        self.assertNotEqual(self.gate("--due", "inputs").returncode, 0)
        with self.assertRaises(ValueError):
            self.call("ready", due=["inputs"])

    def test_redistribute_migrated_later_share_keeps_original_deadline(self):
        self.prepare()
        self.read_code()
        self.append("Finding F01 | deferred | ticket #1, due print: blue | user approved F01 turn 3")
        self.spec["owners"]["F01"]["print"] = "print blue and check paper"
        self.split()
        part = dict(original="print blue and check paper", keep="print blue", add="check paper",
                    coverage=[["print blue", "keep"], ["and check paper", "add"]])
        spec = dict(self.revision(), after="print", split={"F01": part})
        self.approved_change("revise-scopes", "divide printing", **spec)
        self.assertEqual(self.call("status", stage="plan")["spent"], 1)
        self.advance()
        self.read_code(prove=True)
        self.call("ready")
        self.assertEqual(self.gate().returncode, 0)
        self.assertNotEqual(self.gate("--due", "print").returncode, 0)
        with patch.object(cycle, "git", side_effect=self.clean):
            self.call("seal")
        merge = dict(piece="print", head=self.base, target="release", evidence="confirmed")
        with self.assertRaises(ValueError):
            self.call("merged", **merge, due=["print"])
        self.call("merged", **merge)
        self.assertNotEqual(self.gate("--due", "print").returncode, 0)
        self.call("activate", piece="paper", approval="check stock")
        self.code.write_text("print('blue on paper')")
        self.read_code(prove=True)
        self.call("ready", due=["print"])
        self.assertEqual(self.gate("--due", "print").returncode, 0)

    def sibling_defect(self, severity):
        self.prepare()
        self.split()
        self.read_code()
        with patch.object(cycle, "git", side_effect=self.clean):
            self.advance()
        self.validate()
        token = self.reserve()
        self.call("use", token=token)
        self.call("report", token=token, ids=["F09"], evidence="only the print path fails",
                  local={"F09": "new printer only, parser has no printer dependency"})
        self.append(f"Finding F09 | open | {severity} | current: print fails")
        return dict(piece="inputs", head=self.base, target="release", evidence="confirmed")

    def test_policy_only_recorded_local_defect_allows_earlier_merge(self):
        args = self.sibling_defect("Required")
        with self.assertRaises(ValueError):
            self.call("merged", **args, due=["print"])
        self.call("merged", **args)
        self.assertEqual(self.call("status")["active"], ["F09"])
        self.assertNotEqual(self.gate().returncode, 0)
        with self.assertRaises(ValueError):
            self.call("pause", reason="escape")

    def test_policy_critical_still_blocks_merge(self):
        args = self.sibling_defect("Critical")
        with self.assertRaises(ValueError):
            self.call("merged", **args)

    def test_policy_hook_requires_same_brief_as_cli(self):
        slot = self.palette()
        lines = [f"Cycle-Review: {slot['token']}", "Role: gap", "Round: gap", *cycle.GATE["standing_checks"]()]
        data = dict(cwd=str(self.root), tool_name="Agent", tool_input={})
        for brief in ({}, dict(slot["brief"], criteria={}), slot["brief"]):
            data["tool_input"]["prompt"] = "\n".join(lines + ["Review criteria: " + cycle.json.dumps(brief)])
            if brief == slot["brief"]:
                cycle.GATE["before_tool"](data)
            else:
                with self.assertRaises(ValueError):
                    cycle.GATE["before_tool"](data)
        with self.assertRaises(ValueError):
            self.call("use", token=slot["token"], brief=slot["brief"])

    def test_policy_recover_legacy_gap_with_complete_pinned_inventory(self):
        import hashlib
        self.prepare(shared=True)
        self.split(external=self.supplier)
        self.read_code()
        grant = self.call("extend", kind="gap", ids=["F01"], approval="review blue", reason="missing")
        slot = dict(stage="code", role="gap", token="a"*32, piece="inputs", permit=grant["approval"],
                    batch=None, snapshot=grant["snapshot"], plan_digest=None)
        body = b"F01: resolved - blue matched"
        report = self.ledger.with_name("old.txt")
        report.write_bytes(body)
        for event in (dict(action="reserve", **slot), dict(action="use", token=slot["token"], piece="inputs"),
                      dict(action="report", **slot, ids=[], evidence=report.name)):
            self.append(cycle.PREFIX + cycle.json.dumps(event))
        self.append("Review IDs | none")
        before = self.ledger.read_bytes()
        with self.assertRaises(ValueError):
            self.call("credit-report", token=slot["token"], sha256="0"*64, dry_run=True)
        self.assertEqual(before, self.ledger.read_bytes())
        self.approved_change("credit-report", "checked original", token=slot["token"],
                             sha256=hashlib.sha256(body).hexdigest())
        self.call("ready")
        self.assertIn("F01", self.call("status")["external"])
        report.write_bytes(body + b"!")
        self.assertNotEqual(self.gate().returncode, 0)

    def test_policy_existing_legacy_deadlines_upgrade_preserves_old_aliases(self):
        self.prepare()
        self.append("Review IDs | F08\nFinding F08 | open | Required | later: stock")
        self.append("Finding F08 | deferred | ticket #842, due handoff: ink | user approved F08 turn 2")
        self.split(milestones={"F08": ["beta"]})
        self.assertEqual(self.gate("--due", "unknown").returncode, 0)
        with self.assertRaises(ValueError):
            self.call("declare-deadlines", deadlines=dict(points=["launch"], triggers={"F08": ["launch"]}),
                      dry_run=True)
        self.approved_change("declare-deadlines", "points", deadlines=dict(
            points=["beta", "launch"], triggers={"F08": ["launch", "beta"]}))
        self.read_code()
        for point in ("beta", "launch", "handoff", "unknown"):
            with self.assertRaises(ValueError):
                self.call("ready", due=[point])
        self.call("ready")

    def test_policy_local_ownership_does_not_survive_reopen(self):
        args = self.sibling_defect("Required")
        self.append("Finding F09 | rejected | inventory matches | confirmed")
        self.append("Finding F09 | open | Required | current: parser also fails")
        with self.assertRaises(ValueError):
            self.call("merged", **args)

    def test_policy_no_new_unstructured_compound_deadline(self):
        self.prepare()
        self.append("Review IDs | F08\nFinding F08 | open | Required | later: stock")
        self.append("Finding F08 | deferred | ticket #842, due beta or launch: ink | user approved F08 turn 2")
        with self.assertRaises(ValueError):
            self.call("scopes", dry_run=True, **self.spec)

    def test_policy_unverified_supplement_needs_exact_review_and_unchanged_inputs(self):
        slot = self.palette()
        self.colors(slot, "unverified")
        report = self.ledger.with_name("missing.txt")
        report.write_text("F03: resolved — green checked")
        with self.assertRaises(ValueError):
            self.call("supplement", token=slot["token"], evidence=report.name, dry_run=True)
        report.write_text(f"Supplement | {slot['token']} | {slot['snapshot']}\nF03: resolved — green checked")
        self.approved_change("supplement", "recovered", token=slot["token"], evidence=report.name)
        self.assertTrue(self.call("status")["stopped"])
        self.call("extend", kind="resume", approval="resume", ids=[], reason="proof complete")
        self.call("resume")
        self.call("ready")
        self.assertEqual(self.call("status")["spent"], 0)

    def test_policy_changed_assignment_cannot_be_replayed_or_recast_as_ordinary(self):
        slot = self.palette()
        self.colors(slot, "resolved")
        self.call("ready")
        original = self.ledger.read_text()
        self.ledger.write_text(original.replace('"F01": "parse blue"', '"F01": "skip blue"', 1))
        self.assertNotEqual(self.gate().returncode, 0)
        self.ledger.write_text(original)
        self.assertEqual(self.call("status")["spent"], 0)

    def test_policy_no_unassigned_report_credit_or_hidden_verdict(self):
        self.prepare(shared=True)
        self.split()
        self.validate()
        token = self.reserve()
        self.call("use", token=token)
        file = self.ledger.with_name("extra.txt")
        file.write_text("F01: partial — still not blue")
        with self.assertRaises(ValueError):
            self.call("report", token=token, evidence=file.name, ids=[])
        self.assertEqual(len(self.call("status")["pending"]), 1)

    def test_policy_unaffected_ids_cannot_be_approved_with_wrong_scope_or_snapshot(self):
        slot = self.palette()
        self.colors(slot, "unverified")
        self.code.write_text("color = 'changed'")
        file = self.ledger.with_name("appendix.txt")
        file.write_text(f"Supplement | {slot['token']} | {slot['snapshot']}\nF03: resolved — green checked")
        with self.assertRaises(ValueError):
            self.call("supplement", token=slot["token"], evidence=file.name, dry_run=True)

    def test_policy_interrupted_old_reservation_keeps_its_grant(self):
        self.prepare(shared=True)
        self.split()
        self.validate()
        before = self.call("status")["snapshot"]
        slot = dict(stage="code", role="contract", token="a"*32, piece="inputs", permit=None,
                    batch=None, snapshot=before, plan_digest=None)
        self.append(cycle.PREFIX + cycle.json.dumps(dict(action="reserve", **slot)))
        self.call("use", token=slot["token"])
        file = self.ledger.with_name("prior.txt")
        file.write_text("F01: resolved — read blue")
        self.call("report", token=slot["token"], ids=[], evidence=file.name, fulfills=["F01"])
        self.finish(self.reserve("execution"))
        self.call("ready")

    def test_policy_no_repeat_gap_after_historical_report(self):
        self.prepare(shared=True)
        self.split()
        self.read_code()
        grant = self.call("extend", kind="gap", ids=["F01"], approval="review blue", reason="missing")
        slot = dict(stage="code", role="gap", token="a"*32, piece="inputs", permit=grant["approval"],
                    batch=None, snapshot=grant["snapshot"], plan_digest=None)
        for event in (dict(action="reserve", **slot), dict(action="use", token=slot["token"], piece="inputs"),
                      dict(action="report", **slot, ids=[], evidence="checked blue")):
            self.append(cycle.PREFIX + cycle.json.dumps(event))
        self.append("Review IDs | none")
        with self.assertRaises(ValueError):
            self.call("extend", kind="gap", ids=["F01"], approval="repeat", reason="again")

    def test_policy_strict_deadlines_apply_to_publish_and_merge(self):
        self.prepare()
        self.split(deadlines={"points": ["launch"], "triggers": {}})
        self.read_code()
        with patch.object(cycle, "git", side_effect=self.clean), patch.object(cycle, "scan_secrets", return_value=[]):
            with self.assertRaises(ValueError):
                self.call("publish", command="git push", approval="push", target="release", due=["lunach"])
            self.call("publish", command="git push", approval="push", target="release", due=["launch"])
            self.call("seal")
        args = dict(head=self.base, piece="inputs", target="release", evidence="checked")
        with self.assertRaises(ValueError):
            self.call("merged", **args, due=["lunach"])
        self.call("merged", **args, due=["launch"])

    def test_policy_reviewer_disagreement_with_carry_stays_blocking(self):
        self.correction()
        slot = self.call("reserve", role="verify", unchanged={"F01": "blue separate"}, changes="labels.py")
        self.call("use", token=slot["token"], brief=slot["brief"])
        file = self.ledger.with_name("delta.txt")
        file.write_text("F01: regressed — blue lost\nF02: resolved — red ok\nF03: resolved — green ok")
        self.call("report", token=slot["token"], evidence=file.name, ids=[],
                  verdicts={"F03": "resolved"}, proof={"F03": "green parsed"})
        state = self.call("status")
        self.assertTrue(state["stopped"])
        self.assertEqual(state["active"], ["F01"])
        self.assertNotEqual(self.gate().returncode, 0)

    def test_policy_criteria_unchanged_after_review_replay(self):
        slot = self.palette()
        self.colors(slot)
        lines = self.ledger.read_text().splitlines()
        for i, line in enumerate(lines):
            if line.startswith(cycle.PREFIX):
                e = cycle.json.loads(line[len(cycle.PREFIX):])
                if e["action"] == "report" and e.get("token") == slot["token"]:
                    e["outcomes"]["F03"] = "resolved"
                    lines[i] = cycle.PREFIX + cycle.json.dumps(e)
        self.ledger.write_text("\n".join(lines) + "\n")
        self.assertNotEqual(self.gate().returncode, 0)
        with self.assertRaises(ValueError):
            self.call("status")

    def test_policy_strict_archive_links_do_not_restrict_another_ticket(self):
        self.prepare()
        self.append("Review IDs | F08\nFinding F08 | open | Required | later: stock")
        self.append("Finding F08 | deferred | ticket #842, due handoff: ink | user approved F08 turn 2")
        self.split(deadlines={"points": ["beta", "launch"], "triggers": {"F08": ["beta", "launch"]}})
        self.read_code()
        self.complete_ticket()
        self.append("Phase 9: completed 2000-01-01 | none")
        archive = self.ledger.parent / "archive"
        archive.mkdir()
        self.ledger.rename(archive / "progress.label.md")
        self.ledger.write_text("# sample\nReview IDs | none\n")
        for point in ("beta", "launch", "handoff"):
            self.assertNotEqual(self.gate("--due", point).returncode, 0)
        self.assertEqual(self.gate("--due", "elsewhere").returncode, 0)

    def test_policy_hook_cannot_turn_gap_into_discovery(self):
        slot = self.palette()
        lines = [f"Cycle-Review: {slot['token']}", "Role: gap", "Round: full",
                 "Review criteria: " + cycle.json.dumps(slot["brief"]), *cycle.GATE["standing_checks"]()]
        with self.assertRaises(ValueError):
            cycle.GATE["before_tool"](dict(cwd=str(self.root), tool_name="Agent",
                                           tool_input={"prompt": "\n".join(lines)}))
