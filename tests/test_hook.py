import os
import shutil
import subprocess
import tempfile
import unittest

from helpers import GIT_ENV, HOOK, commit, git


class Hook(unittest.TestCase):
    """A repository whose base is rebase-target, left detached there as on the VM."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = os.path.join(self.tmp, "repo")
        os.mkdir(self.repo)
        git(self.repo, "init", "-q", "-b", "rebase-target")
        commit(self.repo, "base: start", "base.txt", "one\ntwo\nthree\n")
        self.old = git(self.repo, "rev-parse", "HEAD")

    def branch(self, name, *subjects, start="rebase-target"):
        git(self.repo, "checkout", "-q", "-b", name, start)
        for subject in subjects:
            commit(self.repo, subject)
        git(self.repo, "checkout", "-q", "--detach", self.old)

    def move_base(self, subject="landed: something", name=None, text=None):
        """What a landing does: rebase-target gains a commit (the working copy stays where it was)."""
        git(self.repo, "checkout", "-q", "rebase-target")
        commit(self.repo, subject, name, text)
        git(self.repo, "checkout", "-q", "--detach", self.old)

    def run_hook(self, ref="refs/heads/rebase-target"):
        env = {**os.environ, **GIT_ENV, "GIT_DIR": "."}
        result = subprocess.run(
            [HOOK],
            cwd=os.path.join(self.repo, ".git"),
            env=env,
            input="0 1 %s\n" % ref,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def tip(self, name):
        return git(self.repo, "rev-parse", name)

    def is_ancestor(self, a, b):
        return subprocess.run(["git", "-C", self.repo, "merge-base", "--is-ancestor", a, b]).returncode == 0

    def test_another_ref_does_nothing(self):
        self.branch("10-a", "a: change")
        self.move_base()
        before = self.tip("10-a")
        self.assertEqual(self.run_hook("refs/heads/10-a"), "")
        self.assertEqual(self.tip("10-a"), before)
        self.assertFalse(os.path.exists(os.path.join(self.repo, ".git", "auto-rebase.log")))

    def test_rebases_a_branch_onto_the_moved_base(self):
        self.branch("10-a", "a: change")
        self.move_base()
        out = self.run_hook()
        self.assertIn("auto-rebase: rebase-target moved to ", out)
        self.assertIn("auto-rebase: 10-a: rebased\n", out)
        self.assertTrue(self.is_ancestor("rebase-target", "10-a"))
        self.assertEqual(git(self.repo, "log", "-1", "--format=%s", "10-a"), "a: change")

    def test_a_branch_already_on_the_base_is_left(self):
        self.branch("10-a", "a: change")
        out = self.run_hook()
        self.assertNotIn("10-a", out)

    def test_a_stack_moves_with_its_tip(self):
        self.branch("10-a", "a: change")
        self.branch("20-b", "b: change", start="10-a")
        self.move_base()
        out = self.run_hook()
        self.assertIn("20-b: rebased", out)
        self.assertNotIn("10-a: rebased", out)
        self.assertTrue(self.is_ancestor("rebase-target", "10-a"))
        self.assertTrue(self.is_ancestor("10-a", "20-b"))
        self.assertTrue(self.is_ancestor("rebase-target", "20-b"))

    def test_a_landed_branch_is_deleted(self):
        self.branch("30-c", "c: change")
        git(self.repo, "checkout", "-q", "rebase-target")
        git(self.repo, "cherry-pick", "-x", "30-c")
        git(self.repo, "checkout", "-q", "--detach", self.old)
        out = self.run_hook()
        self.assertIn("30-c: landed, deleted\n", out)
        self.assertEqual(git(self.repo, "branch", "--list", "30-c"), "")

    def test_a_new_empty_branch_is_not_deleted(self):
        self.branch("40-new")
        self.move_base()
        out = self.run_hook()
        self.assertNotIn("landed", out)
        self.assertNotEqual(git(self.repo, "branch", "--list", "40-new"), "")

    def test_a_conflict_is_left_for_a_person(self):
        self.branch("50-x", "x: edit")
        git(self.repo, "checkout", "-q", "50-x")
        with open(os.path.join(self.repo, "base.txt"), "w") as f:
            f.write("one\nbranch side\nthree\n")
        git(self.repo, "commit", "-q", "-am", "x: edit base")
        git(self.repo, "checkout", "-q", "--detach", self.old)
        before = self.tip("50-x")
        self.move_base("landed: edit base", "base.txt", None)
        git(self.repo, "checkout", "-q", "rebase-target")
        with open(os.path.join(self.repo, "base.txt"), "w") as f:
            f.write("one\nbase side\nthree\n")
        git(self.repo, "commit", "-q", "-am", "landed: edit base differently")
        git(self.repo, "checkout", "-q", "--detach", self.old)
        out = self.run_hook()
        self.assertIn("50-x: conflicts, left for a person\n", out)
        self.assertEqual(self.tip("50-x"), before)
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")

    def test_a_checked_out_branch_is_left_alone(self):
        self.branch("60-y", "y: change")
        self.move_base()
        git(self.repo, "checkout", "-q", "60-y")
        before = self.tip("60-y")
        out = self.run_hook()
        self.assertIn("60-y: checked out, left alone\n", out)
        self.assertEqual(self.tip("60-y"), before)

    def test_a_clean_worktree_under_claude_is_rebased_in_place(self):
        self.branch("70-z", "z: change")
        wt = os.path.join(self.repo, ".claude", "worktrees", "70-z")
        git(self.repo, "worktree", "add", "-q", wt, "70-z")
        self.move_base()
        out = self.run_hook()
        self.assertIn("70-z: rebased in its worktree\n", out)
        self.assertTrue(self.is_ancestor("rebase-target", "70-z"))
        self.assertEqual(git(wt, "rev-parse", "HEAD"), self.tip("70-z"))

    def test_a_dirty_worktree_is_left_alone(self):
        self.branch("70-z", "z: change")
        wt = os.path.join(self.repo, ".claude", "worktrees", "70-z")
        git(self.repo, "worktree", "add", "-q", wt, "70-z")
        with open(os.path.join(wt, "z-change.txt"), "a") as f:
            f.write("uncommitted\n")
        self.move_base()
        before = self.tip("70-z")
        out = self.run_hook()
        self.assertIn("70-z: checked out, left alone\n", out)
        self.assertEqual(self.tip("70-z"), before)

    def test_a_landed_worktree_goes_with_its_branch(self):
        self.branch("80-w", "w: change")
        wt = os.path.join(self.repo, ".claude", "worktrees", "80-w")
        git(self.repo, "worktree", "add", "-q", wt, "80-w")
        git(self.repo, "checkout", "-q", "rebase-target")
        git(self.repo, "cherry-pick", "-x", "80-w")
        git(self.repo, "checkout", "-q", "--detach", self.old)
        out = self.run_hook()
        self.assertIn("80-w: landed, deleted with its worktree\n", out)
        self.assertFalse(os.path.exists(wt))
        self.assertEqual(git(self.repo, "branch", "--list", "80-w"), "")

    def test_a_wip_branch_is_not_rebased(self):
        self.branch("wip-a", "a: change")
        self.move_base()
        before = self.tip("wip-a")
        out = self.run_hook()
        self.assertIn("wip-a: wip, left alone\n", out)
        self.assertNotIn("wip-a: rebased", out)
        self.assertEqual(self.tip("wip-a"), before)

    def test_a_landed_wip_branch_is_not_deleted(self):
        self.branch("wip-c", "c: change")
        git(self.repo, "checkout", "-q", "rebase-target")
        git(self.repo, "cherry-pick", "-x", "wip-c")
        git(self.repo, "checkout", "-q", "--detach", self.old)
        before = self.tip("wip-c")
        out = self.run_hook()
        self.assertNotIn("landed", out)
        self.assertEqual(self.tip("wip-c"), before)

    def test_a_wip_branch_contained_in_the_base_is_not_deleted(self):
        self.branch("wip-c", "c: change")
        git(self.repo, "checkout", "-q", "rebase-target")
        git(self.repo, "merge", "-q", "--ff-only", "wip-c")
        git(self.repo, "checkout", "-q", "--detach", self.old)
        before = self.tip("wip-c")
        out = self.run_hook()
        self.assertNotIn("landed", out)
        self.assertEqual(self.tip("wip-c"), before)

    def test_a_wip_worktree_under_claude_is_left_alone(self):
        self.branch("wip-z", "z: change")
        wt = os.path.join(self.repo, ".claude", "worktrees", "wip-z")
        git(self.repo, "worktree", "add", "-q", wt, "wip-z")
        self.move_base()
        before = self.tip("wip-z")
        out = self.run_hook()
        self.assertNotIn("wip-z: rebased", out)
        self.assertEqual(self.tip("wip-z"), before)
        self.assertEqual(git(wt, "rev-parse", "HEAD"), before)

    def test_a_branch_stacked_on_a_wip_branch_does_not_move_it(self):
        self.branch("wip-a", "a: change")
        self.branch("20-b", "b: change", start="wip-a")
        self.move_base()
        before = self.tip("wip-a")
        out = self.run_hook()
        self.assertIn("20-b: rebased\n", out)
        self.assertTrue(self.is_ancestor("rebase-target", "20-b"))
        self.assertEqual(self.tip("wip-a"), before)

    def test_a_detached_clean_working_copy_follows_the_base(self):
        self.move_base()
        out = self.run_hook()
        self.assertIn("working copy moved to rebase-target\n", out)
        self.assertEqual(self.tip("HEAD"), self.tip("rebase-target"))
        self.assertEqual(git(self.repo, "symbolic-ref", "-q", "HEAD", check=False), "")

    def test_a_dirty_working_copy_stays(self):
        self.move_base()
        with open(os.path.join(self.repo, "base.txt"), "a") as f:
            f.write("local\n")
        out = self.run_hook()
        self.assertNotIn("working copy moved", out)
        self.assertEqual(self.tip("HEAD"), self.old)

    def test_a_working_copy_on_a_branch_stays(self):
        self.move_base()
        git(self.repo, "checkout", "-q", "-b", "mine", self.old)
        out = self.run_hook()
        self.assertNotIn("working copy moved", out)

    def test_it_logs_and_leaves_no_worktree_behind(self):
        self.branch("10-a", "a: change")
        self.move_base()
        out = self.run_hook()
        with open(os.path.join(self.repo, ".git", "auto-rebase.log")) as f:
            logged = f.read()
        for line in out.splitlines():
            self.assertIn(line[len("auto-rebase: "):], logged)
        self.assertFalse(os.path.exists(os.path.join(self.repo, ".git", "auto-rebase")))
        self.assertNotIn("auto-rebase", git(self.repo, "worktree", "list"))

    def test_a_bare_repository_is_served_too(self):
        # The VM's repositories are bare: the hook runs in the repository's own directory, and its
        # worktrees are under it.
        self.branch("10-feature", "feature: add")
        self.move_base()
        bare = os.path.join(self.tmp, "bare.git")
        git(self.tmp, "clone", "-q", "--bare", self.repo, bare)
        env = {**os.environ, **GIT_ENV, "GIT_DIR": "."}
        result = subprocess.run([HOOK], cwd=bare, env=env, input="0 1 refs/heads/rebase-target\n",
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("10-feature: rebased", result.stdout)
        self.assertEqual(git(bare, "rev-parse", "10-feature^"), git(bare, "rev-parse", "rebase-target"))
        self.assertEqual(git(bare, "worktree", "list", "--porcelain").count("worktree "), 1)

    def test_the_hook_survives_its_own_environment(self):
        # Git runs it with GIT_DIR set, and in the git directory, not the working tree.
        self.branch("10-a", "a: change")
        self.move_base()
        self.run_hook()
        self.assertTrue(self.is_ancestor("rebase-target", "10-a"))


if __name__ == "__main__":
    unittest.main()
