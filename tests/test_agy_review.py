"""Tests for scripts/agy-review.sh, run against a fake `agy` on PATH. Run: python3 -m unittest discover tests"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "agy-review.sh"
GIT_IDENTITY = ["-c", "user.email=t@t", "-c", "user.name=t"]

# The fake agy logs its arguments, then does what FAKE_AGY says.
FAKE = """#!/bin/sh
printf '%s\\n' "$@" >> "$FAKE_LOG"
echo "--- cwd $PWD" >> "$FAKE_LOG"
case "$FAKE_AGY" in
  ok) echo "- Required, a.py:1: wrong sign" ;;
  busy) case "$*" in *hydrogen-low*) echo "- Minor, a.py:1: from low" ;; *) echo 'AGY_ERROR: {"short_error":"No capacity available for model"}' >&2 ;; esac ;;
  busy-always) echo 'AGY_ERROR: {"short_error":"No capacity available for model"}' >&2 ;;
  error) echo 'AGY_ERROR: {"reason":"print_timeout"}' >&2 ;;
  denied) echo 'jetski: no output produced, a tool required the "command" permission' >&2 ;;
  exit2) echo partial; exit 2 ;;
  empty) ;;
  quotes) echo '- Minor: the app shows the text AGY_ERROR in a toast' ;;
  edit) echo "x = 3" >> a.py; echo "- Nit: none" ;;
  newfile) echo "y" > new.txt; echo "- Nit: none" ;;
  unicode) echo "more" >> "\u00e9.txt"; echo "- Nit: none" ;;
esac
"""


def git(cwd, *args):
    return subprocess.run(["git", *GIT_IDENTITY, *args], cwd=cwd, capture_output=True, text=True, check=True)


class AgyReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.repo = base / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        (self.repo / "a.py").write_text("x = 1\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "base")
        git(self.repo, "checkout", "-qb", "feat")
        (self.repo / "a.py").write_text("x = 2\n")
        git(self.repo, "commit", "-qam", "committed change")
        self.bin = base / "bin"
        self.bin.mkdir()
        (self.bin / "agy").write_text(FAKE)
        (self.bin / "agy").chmod(0o755)
        self.log = base / "agy.log"
        self.out = base / "scratch" / "agy-1"
        self.brief = base / "brief.md"
        self.brief.write_text("Review against the ticket.\n")

    def run_script(self, mode="ok", *extra, path=None):
        env = {**os.environ, "FAKE_AGY": mode, "FAKE_LOG": str(self.log),
               "PATH": path if path is not None else f"{self.bin}:/usr/bin:/bin"}
        return subprocess.run(["sh", str(SCRIPT), str(self.brief), str(self.out), *extra], cwd=self.repo,
                              env=env, capture_output=True, text=True)

    def calls(self):
        return self.log.read_text().split("--- cwd")[:-1] if self.log.exists() else []

    def test_review_covers_committed_uncommitted_and_untracked_work(self):
        (self.repo / "a.py").write_text("x = 4\n")
        (self.repo / "b.py").write_text("brand_new = True\n")
        res = self.run_script("ok", "--diff", "main")
        self.assertEqual(res.returncode, 0, res.stderr)
        prompt = (self.out / "prompt.md").read_text()
        self.assertIn("Review against the ticket.", prompt)
        self.assertIn("+x = 4", prompt, "uncommitted edit on top of the committed one")
        self.assertIn("-x = 1", prompt, "diff is against the merge base")
        self.assertIn("+brand_new = True", prompt, "untracked file")
        self.assertEqual(res.stdout.strip(), f"AGY=ok {self.out / 'review.md'}")
        self.assertIn("wrong sign", (self.out / "review.md").read_text())

    def test_prompt_overrides_checks_that_ask_to_run_things(self):
        self.run_script("ok", "--diff", "main")
        prompt = (self.out / "prompt.md").read_text()
        self.assertIn("Do not run, rerun, break or re-measure anything", prompt)
        self.assertIn("reason about each check from the code", prompt)

    def test_plan_mode_sends_the_brief_without_a_diff(self):
        res = self.run_script("ok")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertNotIn("diff --git", (self.out / "prompt.md").read_text())

    def test_runs_read_only_from_the_repo_root_and_shows_only_its_own_folder(self):
        self.run_script("ok", "--diff", "main")
        args = self.calls()[0].split("\n")
        self.assertIn("--sandbox", args)
        self.assertEqual(args[args.index("--add-dir") + 1], str(self.out))
        self.assertEqual(args[args.index("--model") + 1], "gemini-4-hydrogen-medium")
        self.assertNotIn("--dangerously-skip-permissions", args)
        self.assertNotIn("--mode", args)
        self.assertIn(str(self.repo.resolve()), self.log.read_text().split("--- cwd ")[1])

    def test_model_can_be_chosen(self):
        self.run_script("ok", "--diff", "main", "--model", "gemini-4-hydrogen-low")
        args = self.calls()[0].split("\n")
        self.assertEqual(args[args.index("--model") + 1], "gemini-4-hydrogen-low")

    def test_failures_are_skipped_with_exit_0(self):
        for mode, reason in (("error", "AGY_ERROR"), ("denied", "no output produced"),
                             ("exit2", "agy exited 2"), ("empty", "empty output")):
            with self.subTest(mode=mode):
                res = self.run_script(mode, "--diff", "main")
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertTrue(res.stdout.startswith("AGY=skipped ("), res.stdout)
                self.assertIn(reason, res.stdout)

    def test_a_review_quoting_an_error_string_is_kept(self):
        res = self.run_script("quotes", "--diff", "main")
        self.assertTrue(res.stdout.startswith("AGY=ok "), res.stdout)

    def test_missing_agy_is_skipped_with_exit_0(self):
        res = self.run_script("ok", "--diff", "main", path="/usr/bin:/bin")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "AGY=skipped (agy not installed)")

    def test_no_capacity_retries_once_on_the_low_model(self):
        res = self.run_script("busy", "--diff", "main")
        self.assertTrue(res.stdout.startswith("AGY=ok "), res.stdout)
        self.assertEqual(len(self.calls()), 2)
        self.assertIn("gemini-4-hydrogen-low", self.calls()[1])
        self.log.unlink()
        res = self.run_script("busy-always", "--diff", "main")
        self.assertEqual(res.stdout.strip(), "AGY=skipped (no capacity)")
        self.assertEqual(len(self.calls()), 2, "no third try")

    def test_an_edit_to_an_already_modified_file_is_caught(self):
        (self.repo / "a.py").write_text("x = 4\n")
        res = self.run_script("edit", "--diff", "main")
        self.assertEqual(res.returncode, 3)
        self.assertIn("AGY=tree-changed", res.stdout)

    def test_a_new_file_is_caught(self):
        res = self.run_script("newfile", "--diff", "main")
        self.assertEqual(res.returncode, 3)
        self.assertIn("AGY=tree-changed", res.stdout)

    def prompt(self):
        return (self.out / "prompt.md").read_text()

    def test_secret_looking_untracked_files_are_never_sent(self):
        for name in (".env.local", "secrets.json", "aws-creds.txt", "server.pem", "deploy.key", "id_rsa"):
            (self.repo / name).write_text(f"TOPSECRET-{name}\n")
        (self.repo / "ok.py").write_text("visible = 1\n")
        self.run_script("ok", "--diff", "main")
        self.assertNotIn("TOPSECRET", self.prompt())
        self.assertIn("+visible = 1", self.prompt())

    def test_non_ascii_untracked_files_are_sent_and_watched(self):
        (self.repo / "\u00e9.txt").write_text("accent\n")
        res = self.run_script("ok", "--diff", "main")
        self.assertIn("+accent", self.prompt())
        self.assertEqual(res.stderr, "")
        res = self.run_script("unicode", "--diff", "main")
        self.assertEqual(res.returncode, 3, res.stdout)

    def test_a_run_from_a_subfolder_still_covers_the_whole_repo(self):
        (self.repo / "sub").mkdir()
        (self.repo / "top.py").write_text("top_level = 1\n")
        env = {**os.environ, "FAKE_AGY": "ok", "FAKE_LOG": str(self.log), "PATH": f"{self.bin}:/usr/bin:/bin"}
        res = subprocess.run(["sh", str(SCRIPT), str(self.brief), str(self.out), "--diff", "main"],
                             cwd=self.repo / "sub", env=env, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("+top_level = 1", self.prompt())

    def test_large_untracked_files_are_named_not_pasted(self):
        (self.repo / "dump.sql").write_text("INSERT big;\n" * 30000)
        self.run_script("ok", "--diff", "main")
        self.assertNotIn("INSERT big", self.prompt())
        self.assertIn("dump.sql", self.prompt())

    def test_user_diff_config_does_not_change_the_prompt(self):
        git(self.repo, "config", "color.ui", "always")
        git(self.repo, "config", "diff.external", "/bin/false")
        (self.repo / "a.py").write_text("x = 4\n")
        self.run_script("ok", "--diff", "main")
        self.assertIn("+x = 4", self.prompt())
        self.assertNotIn("\x1b[", self.prompt())

    def test_an_unknown_base_is_a_skip_not_a_crash(self):
        res = self.run_script("ok", "--diff", "no-such-branch")
        self.assertEqual(res.returncode, 0)
        self.assertEqual(res.stdout.strip(), "AGY=skipped (no merge base with no-such-branch)")
        self.assertEqual(self.calls(), [])

    def test_bad_arguments_exit_2(self):
        res = subprocess.run(["sh", str(SCRIPT)], cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(res.returncode, 2)
        self.assertIn("usage:", res.stderr)

    def test_total_time_fits_one_bash_call(self):
        text = SCRIPT.read_text()
        self.assertIn("--print-timeout 240s", text)
        self.assertIn("600000", (ROOT / "references" / "agy.md").read_text())


if __name__ == "__main__":
    unittest.main()
