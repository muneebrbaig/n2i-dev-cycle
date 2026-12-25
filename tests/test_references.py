import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFS = ROOT / "references"
DOCS = [ROOT / "SKILL.md", ROOT / "README.md", *REFS.glob("*.md")]


def read(rel):
    return (ROOT / rel).read_text()


class RetentionRules(unittest.TestCase):
    def test_cleanup_and_promotion_require_separate_approval(self):
        for path in ("references/improve.md", "SKILL.qwen.md"):
            with self.subTest(path=path):
                text = " ".join(read(path).lower().split())
                for rule in ("older than 90 days", "more than 50", "never overwrite",
                             "before deleting", "before promoting", "separate approval"):
                    self.assertIn(rule, text)
        for path in ("references/findings.md", "SKILL.qwen.md"):
            text = " ".join(read(path).lower().split())
            self.assertNotIn("delete whenever", text)
            self.assertIn("f01", text)
            self.assertIn("full review transcripts", text)

    def test_skill_routes_maintenance_even_without_new_lessons(self):
        self.assertIn("--retention-report", read("references/improve.md"))
        self.assertIn("even when no lessons", " ".join(read("SKILL.md").split()))
        self.assertIn(".n2i-dev-cycle/", read("references/finishing.md").split("## Step 5")[1])


class BlockerRules(unittest.TestCase):
    def test_every_review_must_look_for_production_critical_problems(self):
        section = read("references/prepush-prompt.md").split("## Standing checks")[1]
        self.assertIn("Production-critical:", section)
        for path in ("agents/n2i-prepush-reviewer.md", "references/codex.md", "references/agy.md",
                     "references/build-loop.md", "SKILL.qwen.md"):
            with self.subTest(path=path):
                self.assertIn("Production-critical:", read(path))

    def test_the_due_and_closing_checks_run_where_they_block(self):
        self.assertIn("Add `--due <point>`", read("references/finishing.md"))
        self.assertIn("with `--closing <ticket>`", " ".join(read("references/improve.md").split()))
        qwen = " ".join(read("SKILL.qwen.md").split())
        self.assertIn("--due <point>", qwen)
        self.assertIn("with `--closing <ticket>`", qwen)
        for path in ("references/codex.md", "references/agy.md", "references/build-loop.md", "SKILL.md"):
            with self.subTest(path=path):
                self.assertIn("blocker rules", " ".join(read(path).split()))
        rules = " ".join(read("references/findings.md").split())
        for rule in ("caused by or part of the current change", "approval by ID", "`due development`"):
            self.assertIn(rule, rules)


class ReviewFreeze(unittest.TestCase):
    def test_both_manifests_share_model_risk_and_freeze_instructions(self):
        variants = [read(p) for p in ("SKILL.md", "SKILL.qwen.md")]
        # Legacy Qwen reaches the same procedures through the execution index.
        for start, end in (("**Risk routing.**", "Escalate changes to approved scope."),
                           ("**Phase 5 exit gate.**", "Never repeat completed discovery.")):
            sections = [t[t.index(start):t.index(end) + len(end)] for t in variants]
            self.assertEqual(sections[0], sections[1].replace("references/execution.md", "references/findings.md"))
        legacy_model = variants[1].split("**Model choice.**")[1].split("**Risk routing.**")[0].strip()
        self.assertIn(legacy_model.replace("per `references/execution.md`", "by the table below"),
                      read("references/models.md"))
        for text in variants:
            for marker in ("starting session model", "fresh session", "test-heavy",
                           "current-change Required", "never hold handover", "one independent verification",
                           "stop before another fix", "cycle.py ready", "direct regressions"):
                self.assertIn(marker, text)
        for path in ("references/finishing.md", "SKILL.qwen.md"):
            text = " ".join(read(path).split())
            self.assertIn("verified deltas", text)
            self.assertIn("secret", text)

    def test_pretool_and_stop_are_wired(self):
        hooks = json.loads(read("hooks/settings.snippet.json"))["hooks"]
        for name in ("Agent", "Task", "Bash"):
            self.assertTrue(any(name in h["matcher"] and "review-gate.py" in str(h["hooks"])
                                for h in hooks["PreToolUse"]))
        self.assertIn("pre-push-secret-scan.py", str(hooks["PreToolUse"]))
        for gate in ("review-gate.py", "verify-gate.py"):
            self.assertIn(gate, str(hooks["Stop"]))

    def test_duplicate_rule_scan_distinguishes_regressions_from_cleanup(self):
        rules = read("references/diff-review.md").split("## Duplicated Rules")[1].split("\n## ")[0]
        text = " ".join(rules.split())
        self.assertIn("at least Required", text)
        self.assertIn("review freeze", text)
        self.assertIn("user selects", text)

    def test_delta_boundary_in_prompt_and_agent(self):
        for path in ("references/prepush-prompt.md", "agents/n2i-prepush-reviewer.md"):
            text = " ".join(read(path).lower().split())
            for rule in ("direct regressions", "no discovery", "original failure", "new evidence"):
                self.assertIn(rule, text)
        rules = " ".join(read("references/findings.md").lower().split())
        for marker in ("freeze automatic fixes", "without another review",
                       "remaining budget", "never infer acceptance", "never reset"):
            self.assertIn(marker, rules + " " + read("SKILL.md").lower())


class ReferenceFiles(unittest.TestCase):
    def test_every_reference_mentioned_in_docs_exists(self):
        for doc in DOCS:
            for name in re.findall(r"references/([a-z-]+\.md)", doc.read_text()):
                with self.subTest(doc=doc.name, ref=name):
                    self.assertTrue((REFS / name).exists())

    def test_every_reference_is_listed_in_skill_and_readme(self):
        for ref in REFS.glob("*.md"):
            for doc in ("SKILL.md", "README.md"):
                with self.subTest(ref=ref.name, doc=doc):
                    self.assertIn(f"references/{ref.name}", read(doc))


class DiffReview(unittest.TestCase):
    def setUp(self):
        self.text = read("references/diff-review.md")

    def test_silenced_check_markers_listed(self):
        for marker in ("[Ignore]", "@ts-ignore", "eslint-disable", "#pragma warning disable",
                       "SuppressMessage", "NotImplementedException"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.text)

    def test_mutation_check_restores_the_tree(self):
        section = self.text.split("## Mutation Spot-Check")[1].split("\n## ")[0]
        self.assertIn("Restore", section)
        self.assertIn("git diff", section)
        self.assertIn("read-only", section)

    def test_dead_code_asks_before_deleting_preexisting(self):
        section = self.text.split("## Dead Code")[1].split("\n## ")[0]
        self.assertIn("ask before deleting", section)


class Wiring(unittest.TestCase):
    def test_build_loop_loads_diff_review_in_phase_5(self):
        text = read("references/build-loop.md")
        pre_push = text.split("### Pre-push review")[1].split("\n## ")[0]
        self.assertIn("references/diff-review.md", pre_push)

    def test_build_loop_records_noticed_items_and_hands_them_over(self):
        text = read("references/build-loop.md")
        self.assertIn("Noticed but not touching", text)
        known = text.split("### Known Limitations")[1].split("\n### ")[0]
        self.assertIn("Phase 4: noticed", known)

    def test_tdd_and_verification_point_at_diff_review(self):
        for rel in ("references/tdd.md", "references/verification.md"):
            with self.subTest(ref=rel):
                self.assertIn("diff-review.md", read(rel))

    def test_scan_is_delegated_and_mutation_stays_in_main_agent(self):
        for rel in ("references/diff-review.md", "references/build-loop.md"):
            with self.subTest(ref=rel):
                self.assertIn("n2i-diff-scanner", read(rel))
        execution = read("references/execution.md")
        keep = execution.split("**Keep in the main agent**")[1]
        self.assertIn("mutation spot-check", keep)

    def test_scanner_agent_covers_the_same_markers_as_the_reference(self):
        text = read("agents/n2i-diff-scanner.md")
        for marker in ("[Ignore]", "@ts-ignore", "eslint-disable", "#pragma warning disable",
                       "SuppressMessage", "NotImplementedException", "empty `catch`"):
            with self.subTest(marker=marker):
                self.assertIn(marker, text)

    def test_reviewer_agent_covers_silenced_checks_and_dead_code(self):
        text = read("agents/n2i-prepush-reviewer.md")
        self.assertIn("silenced checks", text)
        self.assertIn("dead code", text)


class DoubtReview(unittest.TestCase):
    def test_high_risk_contracts_are_reviewed_even_when_small(self):
        text = " ".join(read("references/doubt.md").lower().split())
        for marker in ("contract between two repos", "persisted format", "even at one line",
                       "one discovery stage", "no automatic arbitration"):
            self.assertIn(marker, text)

    def test_mutations_and_measurements_belong_to_author(self):
        prompt = read("references/prepush-prompt.md")
        reviewer = read("agents/n2i-prepush-reviewer.md")
        for text in (prompt, reviewer):
            self.assertIn("two settings", text)
            for instruction in ("break the code", "run it under", "re-measure every number"):
                self.assertNotIn(instruction, text)
        checks = read("references/diff-review.md")
        for marker in ("at least two settings", "Linux container", "Main agent only"):
            self.assertIn(marker, checks)

    def test_template_includes_review_inputs_and_risk_checks(self):
        template = read("references/prepush-prompt.md")
        for needle in ("{ticket}", "{spec}", "{base}", "{claims}", "{review_read}", "glossary",
                       "Avoid lists", "Cancel or Retry", "measurements", "{scanner_hits}",
                       "{checklist}", "{round}", "{token}", "{role}", "{findings}"):
            self.assertIn(needle, template)
        for key in ("CODEX", "CODEX_FALLBACK", "REVIEW_ROUNDS_MAX", "REVIEW_CHECKLIST", "REVIEW_READ", "AGY"):
            for path in ("SKILL.md", "SKILL.qwen.md", "README.md", "n2i-dev-cycle.config.example"):
                self.assertIn(key, read(path))

    def test_external_codex_is_separate_from_native_session(self):
        text = " ".join(read("references/codex.md").split())
        for rule in ("codex login status", "CODEX_FALLBACK", "-s read-only", "third-party model",
                     "No routine final gate", "Never reset the count", "native"):
            self.assertIn(rule, text)

    def test_pre_existing_claims_need_a_base_branch_run(self):
        text = read("references/verification.md")
        self.assertIn("a run on the base branch", text)

    def test_doubter_never_receives_the_claim(self):
        self.assertIn("artifact and the contract only", read("references/doubt.md"))
        self.assertIn("Never include the author's reasoning", read("references/doubt.md"))

    def test_doubter_agent_has_no_approval_answer_and_needs_a_contract(self):
        text = read("agents/n2i-doubter.md")
        self.assertIn('Never answer "looks good"', text)
        self.assertIn("contract is missing, stop", text)



class ReviewGuardrails(unittest.TestCase):
    def test_reviewer_uses_all_five_severity_labels(self):
        text = read("agents/n2i-prepush-reviewer.md")
        for label in ("Critical", "Required", "Nit", "Optional", "FYI"):
            with self.subTest(label=label):
                self.assertIn(f"`{label}`", text)

    def test_fixes_require_validation_diff_checks_and_independent_verification(self):
        loop = " ".join(read("references/build-loop.md").split())
        for rule in ("re-run the `diff-review.md` checks on the fixes", "independent verification",
                     "A skip never verifies a fix", "affected consumers"):
            self.assertIn(rule, loop)

    def test_plan_estimates_size_and_rollback(self):
        text = read("references/planning.md")
        self.assertIn("Changed lines (rough)", text)
        self.assertIn("rollback path", text)
        self.assertIn("400", text)

    def test_handover_has_compatibility_and_docs_section(self):
        text = read("references/build-loop.md")
        section = text.split("### Compatibility & Docs")[1].split("\n### ")[0]
        for needle in ("rollback", "backward-compatible", "current state"):
            with self.subTest(needle=needle):
                self.assertIn(needle, section)


class TestsThatCanGoRed(unittest.TestCase):
    def test_tdd_gives_a_red_step_when_the_test_is_the_deliverable(self):
        text = read("references/tdd.md")
        section = text.split("## Tests for Behavior That Already Exists")[1].split("\n## ")[0]
        for needle in ("500", "restore", "ledger"):
            with self.subTest(needle=needle):
                self.assertIn(needle, section)
        verify_red = text.split("**Verify RED**")[1].split("\n\n")[0]
        self.assertIn("Tests for Behavior That Already Exists", verify_red)

    def test_tdd_lists_e2e_patterns_that_cannot_go_red(self):
        section = read("references/tdd.md").split("## Tests That Can't Go Red")[1].split("\n## ")[0]
        for needle in ("client-side route change", "layout", "`.first()`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, section)

    def test_reviewer_agent_knows_the_e2e_patterns(self):
        text = read("agents/n2i-prepush-reviewer.md")
        self.assertIn("client-side route change", text)
        self.assertIn("`.first()`", text)

    def test_no_nested_discovery_and_test_repair_requires_proof(self):
        text = read("agents/n2i-prepush-reviewer.md")
        self.assertIn("Never dispatch another review", text)
        self.assertNotIn("engineering:code-review", text)
        self.assertIn("same controlled break", read("references/build-loop.md"))

    def test_e2e_assertions_are_chosen_from_each_page_source(self):
        text = read("references/frontend-standards.md")
        section = text.split("## Browser Checks")[1].split("\n## ")[0]
        self.assertIn("loading, empty and error", section)


class SpecConformance(unittest.TestCase):
    def test_alignment_gate_checks_decisions_against_spec_rules(self):
        text = read("references/brainstorming.md")
        self.assertIn("general rule", text)
        self.assertIn("second way", text)

    def test_plan_self_review_checks_decisions_and_the_default_path(self):
        section = read("references/planning.md").split("## Plan Self-Review")[1]
        self.assertIn("general rule", section)
        self.assertIn("default path", section)

    def test_duplicated_rules_are_scanned_and_listed(self):
        text = read("references/diff-review.md")
        self.assertIn("## Duplicated Rules", text)
        self.assertIn("every reader", text)
        self.assertIn("DUPLICATE:", read("agents/n2i-diff-scanner.md"))

    def test_reviewer_checks_the_spec_and_the_sibling_diff(self):
        text = read("agents/n2i-prepush-reviewer.md")
        for needle in ("clause by clause", "sibling", "claims to check", "boundary",
                       "default path", "every reader"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        pre_push = read("references/build-loop.md").split("### Pre-push review")[1].split("\n## ")[0]
        self.assertIn("sibling", pre_push)
        self.assertIn("{spec}", read("references/prepush-prompt.md"))

    def test_tests_map_to_acceptance_criteria_and_boundaries(self):
        cycle = read("references/tdd.md").split("## The Cycle")[1].split("\n## ")[0]
        self.assertIn("acceptance criterion", cycle)
        self.assertIn("boundary", cycle)

    def test_pr_follows_repo_rules_and_is_reread(self):
        step = read("references/finishing.md").split("## Step 3")[1].split("\n## ")[0]
        self.assertIn("AGENTS.md", step)
        self.assertIn("re-read", step)
        self.assertIn("left unfixed", step)


class ReadmeCoverage(unittest.TestCase):
    def test_readme_describes_the_new_behaviour(self):
        text = read("README.md")
        for needle in ("diff-review.md", "doubt.md", "Silenced checks", "Mutation spot-check",
                       "n2i-diff-scanner", "n2i-doubter", "`Critical`", "400 changed lines",
                       "noticed", "rollback", "mostly tests"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)


class Evals(unittest.TestCase):
    def test_routing_scenario_has_trigger_and_non_trigger_prompts(self):
        text = read("evals/scenarios.md").split("**S12 — routing**")[1].split("\n**S13")[0]
        trigger, no_trigger = text.split("No trigger")
        self.assertGreaterEqual(trigger.count("\n- `"), 4)
        self.assertGreaterEqual(no_trigger.count("\n- `"), 4)

    def test_skill_description_covers_the_trigger_prompts(self):
        head = read("SKILL.md").split("---")[1]
        for phrase in ("ticket", "feature or bug prompt", "spec document", "fix:", "brainstorm"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, head)


class AgySecondOpinion(unittest.TestCase):
    def test_review_keys_come_only_from_local_data(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / ".n2i-dev-cycle/config"
            config.parent.mkdir()
            config.write_text("REVIEW_READ=one two\nBACKEND_VALIDATE_CMD=echo test && echo more\n")
            command = [sys.executable, str(ROOT / "hooks/cycle.py"), "config"]
            def settings():
                return json.loads(subprocess.check_output(command, cwd=tmp,
                                  env=dict(os.environ, AGY="review", CODEX="review", REVIEW_ROUNDS_MAX="8")))
            self.assertEqual(settings(), {"REVIEW_READ": "one two",
                                          "BACKEND_VALIDATE_CMD": "echo test && echo more"})
            config.write_text('CODEX="plan+review"\nAGY=review\n')
            self.assertEqual(settings(), {"CODEX": "plan+review", "AGY": "review"})

    def test_optional_opinion_never_replaces_review(self):
        text = " ".join(read("references/agy.md").split())
        for rule in ("AGY=skipped", "AGY=tree-changed", "one parallel opinion",
                     "cannot substitute", "never verifies", "may use them to train",
                     "Cycle-Review:", "Give it never the ledger"):
            self.assertIn(rule, text)


class MaintenanceAndWorkarounds(unittest.TestCase):
    def test_maintenance_files_separate_personal_instructions(self):
        self.assertIn("/CLAUDE.local.md", read(".gitignore").splitlines())
        self.assertIn("CLAUDE.local.md", read("CLAUDE.md"))
        self.assertIn("[CLAUDE.md](CLAUDE.md)", read("AGENTS.md"))
        for path in ("AGENTS.md", "CLAUDE.md"):
            self.assertNotRegex(read(path), r"/Users/|## After a release|\.git/info/exclude|local to this checkout")

    def test_model_denial_and_overload_take_different_paths(self):
        models = read("references/models.md").lower()
        for phrase in ("account", "overload", "same model", "haiku → sonnet → opus", "opus → sonnet"):
            self.assertIn(phrase, models)

    def test_database_safety_in_author_and_runner(self):
        for path in ("references/build-loop.md", "agents/n2i-e2e-runner.md"):
            self.assertRegex(read(path).lower(), r"development.{0,65}throwaway")
            self.assertRegex(read(path).lower(), r"production.{0,40}unknown")

    def test_actual_diff_size_before_freeze(self):
        build = read("references/build-loop.md").lower()
        self.assertRegex(build, r"actual.{0,50}diff")
        self.assertRegex(build, r"400.{0,70}split")
        self.assertIn("untracked", build)

    def test_prompt_contains_prior_human_must_fixes(self):
        checks = read("references/prepush-prompt.md").split("## Standing checks")[1]
        self.assertIn("instincts.md", checks)
        self.assertRegex(checks.lower(), r"human.{0,60}must-fix")

    def test_author_remeasures_all_changed_claims(self):
        for path in ("references/build-loop.md", "references/prepush-prompt.md"):
            self.assertIn("every number in every changed claim", read(path).lower())


if __name__ == "__main__":
    unittest.main()
