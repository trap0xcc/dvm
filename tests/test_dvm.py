import os
import shutil
import sys
import tempfile
import unittest

from helpers import Sandbox, commit, git


class Usage(Sandbox):
    def test_no_command_prints_the_usage(self):
        result = self.dvm()
        self.assertEqual(result.returncode, 0)
        self.assertIn("dvm ls, list, branches, graph, g", result.stdout)
        self.assertIn("Settings, from the environment:", result.stdout)
        self.assertEqual(result.stdout, self.dvm("nonsense").stdout)

    def test_a_missing_tool_is_named(self):
        only_python = os.path.join(self.tmp, "only-python")
        os.mkdir(only_python)
        os.symlink(sys.executable, os.path.join(only_python, "python3"))
        result = self.dvm("allow", DEVVM_SSH="fakevm", PATH=only_python)
        self.assertEqual(result.returncode, 1)
        self.assertIn("not found", result.stderr)


class Prefixes(Sandbox):
    def test_a_start_of_a_name_runs_the_command(self):
        for word in ("sh", "sho", "show"):
            result = self.dvm(word, "20")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("+more: add more", result.stdout)
        self.assertIn("diff --git", self.dvm("dif", "20").stdout)
        self.assertEqual(self.dvm("us", "10").returncode, 0)
        self.assertEqual(git(self.host, "config", "dvm.branch"), "10-notes")
        self.assertIn("already the VM's latest", self.dvm("reu").stdout)

    def test_the_short_forms_are_themselves(self):
        self.assertIn("+more: add more", self.dvm("s", "20").stdout)
        self.assertIn("diff --git", self.dvm("d", "20").stdout)
        result = self.dvm("l")  # on main: land refuses, so it ran land and not some other command
        self.assertEqual(result.returncode, 1)
        self.assertIn("dvm land works on rebase-target", result.stderr)

    def test_a_start_that_fits_two_commands_is_refused(self):
        result = self.dvm("di", "20")
        self.assertEqual(result.returncode, 1)
        self.assertIn('"di" starts more than one command: diff, disallow', result.stderr)
        self.assertEqual(result.stdout, "")

    def test_screenshots_and_its_older_names(self):
        shots = os.path.join(self.tmp, "shots")
        os.mkdir(shots)
        open(os.path.join(shots, "a.png"), "w").close()
        for word in ("sc", "screenshots", "shots", "ss"):
            self.assertEqual(self.dvm(word, "1", SHOTS_DIR=shots).returncode, 0, word)
        self.assertEqual(len([c for c in self.calls() if c.startswith("scp")]), 4)

    def test_what_is_not_a_command_prints_the_usage(self):
        for word in ("zzz", "shotsx"):
            result = self.dvm(word)
            self.assertEqual(result.returncode, 0)
            self.assertIn("dvm ls, list, branches, graph, g", result.stdout)


class Branches(Sandbox):
    def setUp(self):
        super().setUp()
        git(self.host, "branch", "rebase-target", "main")  # the host's own, as dvm use leaves it

    def test_graph_lists_the_branches_but_not_release_branches(self):
        self.vm_branch("1.2.x", "20-more", "release: only marks a point")
        git(self.vm, "checkout", "-q", "--detach", "rebase-target")
        out = self.dvm("ls").stdout
        for name in ("10-notes", "20-more", "30-solo"):
            self.assertIn(name, out)
        self.assertNotIn("release: only marks a point", out)

    def test_graph_with_no_branches_prints_nothing(self):
        for name in ("10-notes", "20-more", "30-solo", "1.1.x"):
            git(self.vm, "branch", "-D", name)
        result = self.dvm("ls")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_long_list_with_no_branches_prints_nothing(self):
        for name in ("10-notes", "20-more", "30-solo", "1.1.x"):
            git(self.vm, "branch", "-D", name)
        self.assertEqual(self.dvm("ls", "-l").stdout, "")

    def test_long_list_shows_what_each_is_built_on(self):
        out = self.dvm("ls", "-l").stdout.splitlines()
        by_name = {line.split()[0]: line for line in out if line[:1].isdigit()}
        self.assertIn("notes: add a page", by_name["10-notes"])
        self.assertIn("(on 10)", by_name["20-more"])
        self.assertIn("more: add more", by_name["20-more"])
        self.assertNotIn("(on", by_name["30-solo"])

    def test_long_list_marks_the_branch_used(self):
        self.dvm("use", "10")
        out = self.dvm("ls", "-l").stdout
        self.assertIn("* 10-notes", out)

    def test_show_a_branch_gives_its_commits_and_diff(self):
        result = self.dvm("show", "20")
        self.assertEqual(result.returncode, 0)
        self.assertIn("more: add more", result.stdout)
        self.assertIn("+more: add more", result.stdout)
        self.assertNotIn("notes: add a page", result.stdout)
        self.assertIn("(on top of 10-notes: only its own commits below)", result.stdout)

    def test_show_stat_lists_files(self):
        out = self.dvm("show", "--stat", "20").stdout
        self.assertIn("more.txt", out)
        self.assertNotIn("+more: add more", out)

    def test_show_limited_to_a_path(self):
        out = self.dvm("show", "30", "--", "nothing.txt").stdout
        self.assertNotIn("+solo: add one thing", out)

    def test_diff_a_branch(self):
        result = self.dvm("diff", "20")
        self.assertIn("diff --git", result.stdout)
        self.assertIn("+more: add more", result.stdout)
        self.assertIn("(on top of 10-notes: only its own changes)", result.stderr)

    def test_diff_without_a_branch_is_what_is_checked_out(self):
        self.dvm("use", "10")
        result = self.dvm("diff", "--stat")
        self.assertIn("branch: 10-notes (checked out here)", result.stderr)
        self.assertIn("notes.txt", result.stdout)


class Use(Sandbox):
    def current(self, *args):
        return git(self.host, *args)

    def test_use_by_number(self):
        result = self.dvm("use", "10")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("branch: 10-notes", result.stderr)
        self.assertRegex(result.stdout, r"on 10-notes: [0-9a-f]+ notes: add a page")
        self.assertEqual(self.current("branch", "--show-current"), "rebase-target")
        self.assertEqual(self.current("config", "dvm.branch"), "10-notes")
        self.assertEqual(self.current("log", "-1", "--format=%s"), "notes: add a page")

    def test_use_by_part_of_the_name(self):
        self.dvm("use", "solo")
        self.assertEqual(self.current("config", "dvm.branch"), "30-solo")

    def test_use_by_whole_name(self):
        self.dvm("use", "20-more")
        self.assertEqual(self.current("config", "dvm.branch"), "20-more")

    def test_use_ambiguous(self):
        result = self.dvm("use", "o")
        self.assertEqual(result.returncode, 1)
        self.assertIn('"o" matches more than one branch:', result.stderr)
        self.assertIn("  10-notes", result.stderr)

    def test_use_no_match(self):
        result = self.dvm("use", "zzz")
        self.assertEqual(result.returncode, 1)
        self.assertIn('no branch on devvm matches "zzz"', result.stderr)

    def test_use_without_a_branch(self):
        self.assertEqual(self.dvm("use").returncode, 1)

    def test_use_runs_the_configured_command(self):
        self.dvm("use", "10", DEVVM_USE_CMD="echo ran > used.txt")
        self.assertTrue(os.path.exists(os.path.join(self.host, "used.txt")))

    def test_use_runs_nothing_when_not_configured(self):
        self.dvm("use", "10")
        self.assertFalse(os.path.exists(os.path.join(self.host, "used.txt")))

    def test_use_rebases_onto_what_has_landed(self):
        commit(self.host, "landed: something new")
        result = self.dvm("use", "30")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("rebased onto main", result.stdout)
        git(self.host, "merge-base", "--is-ancestor", "main", "HEAD")

    def test_use_a_branch_that_does_not_rebase_cleanly(self):
        commit(self.vm, "clash: vm side", "file.txt", "vm\n")  # on a detached head: not a branch
        git(self.vm, "checkout", "-q", "--detach", "rebase-target")
        self.vm_branch("40-clash", "main", "clash: change file")
        with open(os.path.join(self.vm, "file.txt"), "w") as f:
            f.write("branch side\n")
        git(self.vm, "commit", "-q", "-am", "clash: edit file")
        git(self.vm, "checkout", "-q", "--detach", "rebase-target")
        with open(os.path.join(self.host, "file.txt"), "w") as f:
            f.write("host side\n")
        git(self.host, "commit", "-q", "-am", "landed: edit file")
        result = self.dvm("use", "40")
        self.assertEqual(result.returncode, 1)
        self.assertIn("does not rebase cleanly onto main", result.stderr)

    def test_reset_goes_back_to_main_and_forgets_the_branch(self):
        self.dvm("use", "10")
        result = self.dvm("reset", DEVVM_USE_CMD="echo ran > used.txt")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.current("branch", "--show-current"), "rebase-target")
        self.assertEqual(self.current("rev-parse", "HEAD"), self.current("rev-parse", "main"))
        self.assertNotIn("dvm.branch", self.current("config", "--list"))
        self.assertTrue(os.path.exists(os.path.join(self.host, "used.txt")))
        self.assertIn("nothing checked out with dvm use yet", self.dvm("land").stderr)

    def test_reset_asks_before_discarding_changes(self):
        self.dvm("use", "10")
        with open(os.path.join(self.host, "notes.txt"), "a") as f:
            f.write("local edit\n")
        result = self.dvm("reset", input="n\n")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.current("config", "dvm.branch"), "10-notes")

    def test_use_asks_before_discarding_changes(self):
        with open(os.path.join(self.host, "file.txt"), "a") as f:
            f.write("local edit\n")
        refused = self.dvm("use", "10", input="n\n")
        self.assertEqual(refused.returncode, 1)
        self.assertEqual(self.current("branch", "--show-current"), "main")
        accepted = self.dvm("use", "10", input="y\n")
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertEqual(self.current("branch", "--show-current"), "rebase-target")

    def test_next_takes_the_lowest_number(self):
        result = self.dvm("next")
        self.assertIn("branch: 10-notes", result.stderr)
        self.assertEqual(self.current("config", "dvm.branch"), "10-notes")

    def test_reuse_needs_a_use_first(self):
        result = self.dvm("reuse")
        self.assertEqual(result.returncode, 1)
        self.assertIn("nothing checked out with dvm use yet", result.stderr)

    def test_reuse_when_already_the_latest(self):
        self.dvm("use", "10")
        result = self.dvm("reuse")
        self.assertEqual(result.returncode, 0)
        self.assertIn("10-notes here is already the VM's latest", result.stdout)

    def test_reuse_when_the_vm_has_a_newer_copy(self):
        self.dvm("use", "10")
        git(self.vm, "checkout", "-q", "10-notes")
        commit(self.vm, "notes: another change", "notes2.txt")
        git(self.vm, "checkout", "-q", "--detach", "rebase-target")
        result = self.dvm("reuse")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("another change", git(self.host, "log", "-1", "--format=%s"))

    def test_reuse_when_the_branch_is_gone(self):
        self.dvm("use", "30")
        git(self.vm, "branch", "-D", "30-solo")
        result = self.dvm("reuse")
        self.assertEqual(result.returncode, 1)
        self.assertIn("30-solo is no longer on devvm (landed?)", result.stderr)


class Land(Sandbox):
    def test_land_pushes_the_base_and_moves_main(self):
        self.dvm("use", "10")
        head = git(self.host, "rev-parse", "HEAD")
        result = self.dvm("land")
        self.assertEqual(result.returncode, 0, result.stderr)
        landed = git(self.host, "rev-parse", "HEAD")
        self.assertEqual(git(self.vm, "rev-parse", "rebase-target"), landed)
        self.assertEqual(git(self.host, "rev-parse", "main"), landed)
        self.assertEqual(git(self.host, "log", "-1", "--format=%s"), "notes: add a page")
        self.assertTrue(head)

    def test_land_with_a_branch_uses_it_first(self):
        result = self.dvm("land", "10")
        self.assertEqual(result.returncode, 0, result.stderr)
        landed = git(self.host, "rev-parse", "HEAD")
        self.assertEqual(git(self.vm, "rev-parse", "rebase-target"), landed)
        self.assertEqual(git(self.host, "rev-parse", "main"), landed)
        self.assertEqual(git(self.host, "log", "-1", "--format=%s"), "notes: add a page")

    def test_land_runs_the_use_command_once_on_what_landed(self):
        ran = os.path.join(tempfile.mkdtemp(), "ran.txt")
        self.addCleanup(shutil.rmtree, os.path.dirname(ran), True)
        cmd = "git rev-parse HEAD >> " + ran
        self.dvm("use", "10")
        self.assertEqual(self.dvm("land", DEVVM_USE_CMD=cmd).returncode, 0)
        with open(ran) as f:
            self.assertEqual(f.read().split(), [git(self.host, "rev-parse", "HEAD")])

    def test_land_with_a_branch_runs_the_use_command_once(self):
        ran = os.path.join(tempfile.mkdtemp(), "ran.txt")
        self.addCleanup(shutil.rmtree, os.path.dirname(ran), True)
        result = self.dvm("land", "10", DEVVM_USE_CMD="git rev-parse HEAD >> " + ran)
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(ran) as f:
            self.assertEqual(f.read().split(), [git(self.host, "rev-parse", "HEAD")])

    def test_land_with_a_branch_that_does_not_exist_lands_nothing(self):
        before = git(self.host, "rev-parse", "main")
        result = self.dvm("land", "99")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(git(self.host, "rev-parse", "main"), before)

    def test_land_moves_the_branch_devvm_main_names(self):
        # A repository that still calls its branch master says so in DEVVM_MAIN.
        git(self.host, "branch", "-m", "main", "master")
        self.dvm("use", "10", DEVVM_MAIN="master")
        result = self.dvm("land", DEVVM_MAIN="master")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(git(self.host, "rev-parse", "master"), git(self.host, "rev-parse", "HEAD"))

    def test_land_only_works_on_the_base(self):
        self.dvm("use", "10")
        git(self.host, "checkout", "-q", "main")
        result = self.dvm("land")
        self.assertEqual(result.returncode, 1)
        self.assertIn("dvm land works on rebase-target", result.stderr)

    def test_land_needs_a_use_first(self):
        git(self.host, "checkout", "-q", "-b", "rebase-target")
        result = self.dvm("land")
        self.assertEqual(result.returncode, 1)
        self.assertIn("nothing checked out with dvm use yet", result.stderr)


class PublicRemote(Sandbox):
    def setUp(self):
        super().setUp()
        self.origin = os.path.join(self.tmp, "origin.git")
        git(self.tmp, "init", "-q", "--bare", "-b", "main", self.origin)
        git(self.host, "remote", "add", "origin", self.origin)

    def land_one(self, subject="landed: one thing"):
        return commit(self.host, subject)


class Publish(PublicRemote):
    def test_publish_pushes_the_new_commits_then_has_nothing_to_push(self):
        self.land_one("landed: one")
        self.land_one("landed: two")
        git(self.host, "tag", "v1")
        result = self.dvm("publish")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("3 commits to push to origin/main", result.stdout)
        self.assertIn("landed: two", result.stdout)
        self.assertEqual(git(self.origin, "rev-parse", "main"), git(self.host, "rev-parse", "main"))
        self.assertEqual(git(self.origin, "tag"), "")
        self.assertEqual(git(self.origin, "for-each-ref", "--format=%(refname:short)", "refs/heads").split(), ["main"])
        again = self.dvm("push")
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn("nothing to push", again.stdout)
        self.land_one("landed: three")
        self.assertIn("1 commit to push", self.dvm("pu").stdout)

    def test_publish_lists_a_capped_number_of_commits(self):
        for i in range(25):
            self.land_one("landed: %d" % i)
        out = self.dvm("publish").stdout
        self.assertIn("26 commits to push", out)
        self.assertIn("... and 6 more", out)

    def test_publish_refuses_a_diverged_origin_and_leaves_it(self):
        self.land_one("landed: one")
        self.dvm("publish")
        other = os.path.join(self.tmp, "other")
        git(self.tmp, "clone", "-q", self.origin, other)
        theirs = commit(other, "theirs: elsewhere")
        git(other, "push", "-q", "origin", "main")
        self.land_one("landed: two")
        result = self.dvm("publish")
        self.assertEqual(result.returncode, 1)
        self.assertIn("not an ancestor", result.stderr)
        self.assertEqual(git(self.origin, "rev-parse", "main"), theirs)

    def test_publish_follows_devvm_main(self):
        git(self.host, "checkout", "-q", "-b", "trunk", "main")
        commit(self.host, "trunk: only here")
        result = self.dvm("publish", DEVVM_MAIN="trunk")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("origin/trunk", result.stdout)
        self.assertEqual(git(self.origin, "for-each-ref", "--format=%(refname:short)", "refs/heads").split(), ["trunk"])

    def test_publish_to_another_remote(self):
        other = os.path.join(self.tmp, "other.git")
        git(self.tmp, "init", "-q", "--bare", "-b", "main", other)
        git(self.host, "remote", "add", "public", other)
        result = self.dvm("publish", "public")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(git(other, "rev-parse", "main"), git(self.host, "rev-parse", "main"))
        self.assertEqual(git(self.origin, "for-each-ref", "refs/heads"), "")

    def test_publish_refuses_a_vm_remote_and_a_missing_one(self):
        result = self.dvm("publish", "devvm")
        self.assertEqual(result.returncode, 1)
        self.assertIn("VM remote", result.stderr)
        git(self.host, "remote", "remove", "origin")
        result = self.dvm("publish")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no remote named origin", result.stderr)

    def unreachable_origin(self):
        # An ssh that logs what it was given and cannot connect, as for a host that is down.
        fake = os.path.join(self.tmp, "fake-ssh")
        with open(fake, "w") as f:
            f.write('#!/bin/sh\necho "fake-ssh $*" >> "$STUB_LOG"\nexit 255\n')
        os.chmod(fake, 0o755)
        git(self.host, "remote", "set-url", "origin", "ssh://unreachable.invalid/origin.git")
        return fake

    def test_publish_gives_up_quickly_on_an_unreachable_host(self):
        fake = self.unreachable_origin()
        self.land_one()
        result = self.dvm("publish", GIT_SSH_COMMAND=fake + " -i key")
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot fetch from origin (unreachable, or it refused); nothing pushed", result.stderr)
        # The command already set is kept, and the timeout comes after what it had.
        self.assertTrue(any(c.startswith("fake-ssh -i key -o ConnectTimeout=10 ") for c in self.calls()), self.calls())

    def test_publish_adds_the_timeout_to_core_sshcommand(self):
        fake = self.unreachable_origin()
        git(self.host, "config", "core.sshCommand", fake)
        self.assertEqual(self.dvm("publish").returncode, 1)
        self.assertTrue(any(c.startswith("fake-ssh -o ConnectTimeout=10 ") for c in self.calls()), self.calls())


class Outgoing(PublicRemote):
    def refs(self):
        return git(self.origin, "for-each-ref", "refs/heads")

    def test_ahead_only(self):
        commit(self.host, "alpha: one", name="a.txt")
        commit(self.host, "beta: two", name="b.txt")
        self.dvm("publish")
        commit(self.host, "gamma: three", name="c.txt")
        commit(self.host, "delta: four", name="d.txt")
        before = self.refs()
        result = self.dvm("outgoing")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("fetching origin", result.stdout)
        self.assertIn("main is 2 ahead of origin/main, 0 behind", result.stdout)
        self.assertIn("delta: four", result.stdout)
        self.assertIn("gamma: three", result.stdout)
        self.assertNotIn("beta: two", result.stdout)
        self.assertNotIn("only on origin/main", result.stdout)
        self.assertEqual(self.refs(), before)

    def test_up_to_date(self):
        self.dvm("publish")
        for word in ("outgoing", "out", "o"):
            result = self.dvm(word)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("main is up to date with origin/main", result.stdout)

    def test_the_remote_has_no_branch(self):
        self.land_one("landed: one")
        result = self.dvm("out")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("origin has no main: publish would create it with 2 commits", result.stdout)
        self.assertIn("landed: one", result.stdout)
        self.assertEqual(self.refs(), "")
        stat = self.dvm("out", "--stat").stdout
        self.assertIn("landed.txt", stat)

    def test_behind_and_diverged(self):
        self.land_one("landed: one")
        self.dvm("publish")
        other = os.path.join(self.tmp, "other")
        git(self.tmp, "clone", "-q", self.origin, other)
        commit(other, "theirs: elsewhere", name="theirs.txt")
        git(other, "push", "-q", "origin", "main")
        result = self.dvm("out")
        self.assertIn("main is 0 ahead of origin/main, 1 behind", result.stdout)
        self.assertIn("1 commit only on origin/main (publish would refuse)", result.stdout)
        self.assertIn("theirs: elsewhere", result.stdout)
        self.land_one("landed: two")
        result = self.dvm("out")
        self.assertIn("main is 1 ahead of origin/main, 1 behind", result.stdout)
        self.assertIn("landed: two", result.stdout)
        self.assertIn("theirs: elsewhere", result.stdout)
        self.assertEqual(self.dvm("publish").returncode, 1)

    def test_the_lists_are_capped(self):
        for i in range(25):
            self.land_one("landed: %d" % i)
        self.dvm("publish")
        for i in range(23):
            commit(self.host, "more: %d" % i, name="m.txt")
        self.assertIn("... and 3 more", self.dvm("out").stdout)

    def test_stat_diff_and_show(self):
        self.dvm("publish")
        commit(self.host, "alpha: one", name="a.txt", text="in a\n")
        commit(self.host, "beta: two", name="b.txt", text="in b\n")
        stat = self.dvm("out", "--stat").stdout
        self.assertIn("a.txt", stat)
        self.assertIn("b.txt", stat)
        self.assertNotIn("alpha: one", stat.split("0 behind")[1])
        diff = self.dvm("out", "-p").stdout
        self.assertIn("+in a", diff)
        self.assertIn("+in b", diff)
        self.assertEqual(self.dvm("out", "--diff").stdout, diff)
        shown = self.dvm("out", "-s").stdout
        self.assertIn("alpha: one", shown)
        self.assertIn("beta: two", shown)
        self.assertIn("+in a", shown)
        self.assertEqual(self.dvm("out", "--show").stdout, shown)

    def test_a_path_limits_them(self):
        self.dvm("publish")
        commit(self.host, "alpha: one", name="a.txt", text="in a\n")
        commit(self.host, "beta: two", name="b.txt", text="in b\n")
        for flag in ("--stat", "-p", "-s"):
            out = self.dvm("out", flag, "--", "a.txt").stdout
            self.assertIn("a.txt", out)
            self.assertNotIn("b.txt", out)
        self.assertNotIn("+in b", self.dvm("out", "-p", "--", "a.txt").stdout)

    def test_diff_of_diverged_shows_only_what_main_adds(self):
        self.dvm("publish")
        other = os.path.join(self.tmp, "other")
        git(self.tmp, "clone", "-q", self.origin, other)
        commit(other, "theirs: elsewhere", name="theirs.txt")
        git(other, "push", "-q", "origin", "main")
        commit(self.host, "alpha: one", name="a.txt")
        out = self.dvm("out", "-p").stdout
        self.assertIn("a.txt", out)
        self.assertNotIn("theirs.txt", out.split("only on origin/main")[-1].split("diff --git")[1])

    def test_another_remote_and_the_refusals(self):
        other = os.path.join(self.tmp, "other.git")
        git(self.tmp, "init", "-q", "--bare", "-b", "main", other)
        git(self.host, "remote", "add", "public", other)
        self.assertIn("no main: publish would create", self.dvm("out", "public").stdout)
        result = self.dvm("out", "devvm")
        self.assertEqual(result.returncode, 1)
        self.assertIn("VM remote", result.stderr)
        self.assertEqual(self.dvm("out", "devvm-x").returncode, 1)
        self.assertEqual(self.dvm("out", "--nope").returncode, 1)
        self.assertEqual(self.dvm("out", "public", "origin").returncode, 1)
        git(self.host, "remote", "remove", "origin")
        self.assertIn("no remote named origin", self.dvm("out").stderr)


class TwoVMs(Sandbox):
    """The host has two VMs of the repository, devvm-a (the sandbox's) and devvm-b, with a branch
    name in common (10-notes, with other changes on each)."""

    def setUp(self):
        super().setUp()
        git(self.host, "remote", "rename", "devvm", "devvm-a")
        git(self.host, "branch", "rebase-target", "main")
        self.vm_a = self.vm
        self.vm_b = os.path.join(self.tmp, "vm-b")
        shutil.copytree(self.vm_a, self.vm_b)
        for name in ("10-notes", "20-more", "30-solo", "1.1.x"):
            git(self.vm_b, "branch", "-D", name)
        git(self.vm_b, "checkout", "-q", "-b", "10-notes", "main")
        commit(self.vm_b, "notes: the other VM's page")
        git(self.vm_b, "checkout", "-q", "-b", "40-other", "main")
        commit(self.vm_b, "other: only on b")
        git(self.vm_b, "checkout", "-q", "--detach", "rebase-target")
        git(self.host, "remote", "add", "devvm-b", self.vm_b)
        git(self.host, "remote", "add", "origin", self.vm_b)  # not a VM: ignored

    def test_the_graph_shows_both(self):
        out = self.dvm("ls").stdout
        for ref in ("devvm-a/10-notes", "devvm-a/30-solo", "devvm-b/10-notes", "devvm-b/40-other", "devvm-a/rebase-target",
                    "devvm-b/rebase-target"):
            self.assertIn(ref, out)
        self.assertNotIn("origin/", out)

    def test_the_long_list_names_each_remote(self):
        out = self.dvm("ls", "-l").stdout
        self.assertLess(out.index("devvm-a:"), out.index("30-solo"))
        self.assertLess(out.index("30-solo"), out.index("devvm-b:"))
        self.assertLess(out.index("devvm-b:"), out.index("40-other"))
        self.assertIn("other: only on b", out)

    def test_use_finds_the_one_remote_that_has_it(self):
        result = self.dvm("use", "40")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("branch: devvm-b/40-other", result.stderr)
        self.assertEqual(git(self.host, "config", "dvm.branch"), "40-other")
        self.assertEqual(git(self.host, "config", "dvm.remote"), "devvm-b")
        self.dvm("use", "solo")
        self.assertEqual(git(self.host, "config", "dvm.remote"), "devvm-a")

    def test_a_clash_lists_the_candidates(self):
        for want in ("10", "10-notes", "notes"):
            result = self.dvm("use", want)
            self.assertEqual(result.returncode, 1, want)
            self.assertIn("  devvm-a/10-notes", result.stderr)
            self.assertIn("  devvm-b/10-notes", result.stderr)
        self.assertEqual(git(self.host, "branch", "--show-current"), "main")
        self.assertEqual(self.dvm("show", "10").returncode, 1)
        self.assertEqual(self.dvm("diff", "10").returncode, 1)

    def test_remote_and_branch_picks_one(self):
        for want in ("devvm-b/10-notes", "devvm-b/10"):
            result = self.dvm("use", want)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(git(self.host, "config", "dvm.remote"), "devvm-b")
            self.assertEqual(git(self.host, "log", "-1", "--format=%s"), "notes: the other VM's page")
        self.dvm("use", "devvm-a/10")
        self.assertEqual(git(self.host, "log", "-1", "--format=%s"), "notes: add a page")
        self.assertIn("the other VM's page", self.dvm("show", "devvm-b/10").stdout)

    def test_land_pushes_the_base_to_every_remote(self):
        result = self.dvm("land", "40")
        self.assertEqual(result.returncode, 0, result.stderr)
        landed = git(self.host, "rev-parse", "HEAD")
        self.assertEqual(git(self.vm_b, "rev-parse", "rebase-target"), landed)
        self.assertEqual(git(self.vm_a, "rev-parse", "rebase-target"), landed)
        self.assertEqual(git(self.host, "rev-parse", "main"), landed)
        self.assertIn("rebase-target pushed to devvm-b, devvm-a", result.stdout)
        self.assertNotIn("not pushed", result.stderr)

    def test_land_skips_a_remote_that_has_diverged(self):
        git(self.vm_a, "checkout", "-q", "--detach", "main")
        git(self.vm_a, "branch", "-f", "rebase-target", "main")
        git(self.vm_a, "checkout", "-q", "rebase-target")
        commit(self.vm_a, "a: work not landed")
        a_before = git(self.vm_a, "rev-parse", "rebase-target")
        result = self.dvm("land", "40")
        self.assertEqual(result.returncode, 0, result.stderr)
        landed = git(self.host, "rev-parse", "HEAD")
        self.assertEqual(git(self.vm_b, "rev-parse", "rebase-target"), landed)
        self.assertEqual(git(self.vm_a, "rev-parse", "rebase-target"), a_before)
        self.assertEqual(git(self.host, "rev-parse", "main"), landed)
        self.assertIn("devvm-a: not pushed (rebase-target is not an ancestor", result.stderr)
        self.assertNotIn("devvm-a", result.stdout)

    def test_land_passes_over_a_remote_that_is_ahead_quietly(self):
        self.dvm("use", "40")
        landed = git(self.host, "rev-parse", "HEAD")
        result = self.dvm("land")
        self.assertEqual(result.returncode, 0, result.stderr)
        # landing again from the landed state: both remotes already have it
        again = self.dvm("land")
        self.assertNotIn("not pushed", again.stderr)
        self.assertEqual(git(self.vm_a, "rev-parse", "rebase-target"), git(self.host, "rev-parse", "main"))
        self.assertTrue(landed)

    def test_land_goes_on_when_a_remote_is_unreachable(self):
        self.dvm("use", "40")
        git(self.host, "remote", "set-url", "devvm-a", os.path.join(self.tmp, "gone"))
        a_before = git(self.vm_a, "rev-parse", "rebase-target")
        result = self.dvm("land")
        self.assertEqual(result.returncode, 0, result.stderr)
        landed = git(self.host, "rev-parse", "HEAD")
        self.assertEqual(git(self.vm_b, "rev-parse", "rebase-target"), landed)
        self.assertEqual(git(self.host, "rev-parse", "main"), landed)
        self.assertEqual(git(self.vm_a, "rev-parse", "rebase-target"), a_before)
        self.assertIn("devvm-a: not pushed", result.stderr)

    def test_devvm_remote_lands_to_that_one_only(self):
        a_before = git(self.vm_a, "rev-parse", "rebase-target")
        result = self.dvm("land", "40", DEVVM_REMOTE="devvm-b")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(git(self.vm_a, "rev-parse", "rebase-target"), a_before)
        self.assertEqual(git(self.vm_b, "rev-parse", "rebase-target"), git(self.host, "rev-parse", "HEAD"))
        self.assertNotIn("not pushed", result.stderr)

    def test_land_needs_the_recorded_remote(self):
        self.dvm("use", "devvm-a/30")
        git(self.host, "config", "--unset", "dvm.remote")
        result = self.dvm("land")
        self.assertEqual(result.returncode, 1)
        self.assertIn("run dvm use first", result.stderr)

    def test_next_takes_the_lowest_number_of_all(self):
        result = self.dvm("next")
        self.assertEqual(result.returncode, 1)
        self.assertIn("  devvm-a/10-notes", result.stderr)
        self.assertIn("  devvm-b/10-notes", result.stderr)
        git(self.vm_b, "branch", "-D", "10-notes")
        self.assertEqual(self.dvm("next").returncode, 0)
        self.assertEqual(git(self.host, "config", "dvm.remote"), "devvm-a")
        git(self.vm_a, "branch", "-D", "20-more")
        git(self.vm_a, "branch", "-D", "10-notes")
        self.dvm("next")
        self.assertEqual(git(self.host, "config", "dvm.remote"), "devvm-a")  # 30-solo
        git(self.vm_a, "branch", "-D", "30-solo")
        self.dvm("next")
        self.assertEqual(git(self.host, "config", "dvm.remote"), "devvm-b")

    def test_reuse_and_old_follow_the_recorded_remote(self):
        self.dvm("use", "40")
        self.assertIn("* 40-other", self.dvm("ls", "-l").stdout)
        self.assertNotIn("(old)", self.dvm("ls", "-l").stdout)
        git(self.vm_b, "checkout", "-q", "40-other")
        commit(self.vm_b, "other: a newer change", "other2.txt")
        git(self.vm_b, "checkout", "-q", "--detach", "rebase-target")
        self.assertIn("(old)", self.dvm("ls", "-l").stdout)
        self.assertEqual(self.dvm("reuse").returncode, 0)
        self.assertEqual(git(self.host, "log", "-1", "--format=%s"), "other: a newer change")

    def test_a_vm_command_needs_one_vm(self):
        shots = os.path.join(self.tmp, "shots")
        os.mkdir(shots)
        open(os.path.join(shots, "a.png"), "w").close()
        for result in (self.dvm("ss", "1", SHOTS_DIR=shots), self.dvm("allow")):
            self.assertEqual(result.returncode, 1)
            self.assertIn("run dvm use first, or set DEVVM_REMOTE", result.stderr)
        self.assertEqual(self.calls(), [])

        self.dvm("use", "40")  # recorded: devvm-b
        git(self.host, "remote", "set-url", "devvm-b", "bvm:/srv/repo")
        self.dvm("allow", DEVVM_ALLOW_FILE=os.path.join(self.tmp, "none"))
        self.assertEqual(self.calls()[0], "ssh bvm")

    def test_devvm_remote_means_exactly_that_one(self):
        out = self.dvm("ls", "-l", DEVVM_REMOTE="devvm-b").stdout
        self.assertIn("10-notes", out)
        self.assertNotIn("30-solo", out)
        self.assertNotIn("devvm-b:", out)
        self.assertNotIn("devvm-b/", self.dvm("ls", DEVVM_REMOTE="devvm-b").stdout.replace("devvm-b/rebase-target", ""))
        self.assertEqual(self.dvm("use", "10", DEVVM_REMOTE="devvm-b").returncode, 0)
        self.assertEqual(self.dvm("use", "30", DEVVM_REMOTE="devvm-b").returncode, 1)

    def test_one_remote_reads_as_before(self):
        git(self.host, "remote", "remove", "devvm-b")
        out = self.dvm("ls").stdout
        self.assertIn("10-notes", out)
        self.assertNotIn("devvm-a/10-notes", out)
        self.assertNotIn("devvm-a:", self.dvm("ls", "-l").stdout)
        result = self.dvm("use", "10")
        self.assertIn("branch: 10-notes", result.stderr)
        self.assertEqual(self.dvm("land").returncode, 0)


class Shots(Sandbox):
    def setUp(self):
        super().setUp()
        self.shots = os.path.join(self.tmp, "shots")
        os.mkdir(self.shots)
        self.files = []
        for i, name in enumerate(["old one.png", "middle.jpg", "new.png"]):  # oldest first
            path = os.path.join(self.shots, name)
            open(path, "w").close()
            os.utime(path, (1000 + i * 100, 1000 + i * 100))
            self.files.append(path)
        open(os.path.join(self.shots, "notes.txt"), "w").close()

    def ss(self, *args, **kw):
        return self.dvm("ss", *args, SHOTS_DIR=self.shots, **{"DEVVM_SSH": "fakevm", **kw})

    def test_lists_the_newest_first_and_quits_on_enter(self):
        result = self.ss(input="\n")
        lines = result.stdout.splitlines()
        self.assertRegex(lines[0], r"^\s*1 .*new\.png$")
        self.assertRegex(lines[2], r"^\s*3 .*old one\.png$")
        self.assertNotIn("notes.txt", result.stdout)
        self.assertEqual([c for c in self.calls() if c.startswith("scp")], [])

    def test_send_numbers_and_ranges(self):
        result = self.ss("1", "3")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), ["scp -q -- %s %s fakevm:/tmp/" % (self.files[2], self.files[0])])
        self.assertIn("sent to fakevm:/tmp/:", result.stdout)
        self.assertIn("  new.png", result.stdout)

    def test_a_range_is_in_order_and_each_file_once(self):
        self.ss("2-3", "3")
        self.assertEqual(self.calls(), ["scp -q -- %s %s fakevm:/tmp/" % (self.files[1], self.files[0])])

    def test_destination_can_be_set(self):
        self.ss("1", SHOTS_DEST="elsewhere:/x/")
        self.assertTrue(self.calls()[0].endswith(" elsewhere:/x/"))

    def test_the_limit(self):
        result = self.ss("1-3", SHOTS_MAX="2")
        self.assertEqual(result.returncode, 1)
        self.assertIn("that is 3 files; the limit is 2 (set SHOTS_MAX to raise it)", result.stderr)

    def test_no_such_number(self):
        result = self.ss("9")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no number 9", result.stderr)

    def test_not_a_number(self):
        result = self.ss("x")
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a number or range: x", result.stderr)

    def test_prompt_sends_a_choice(self):
        self.ss(input="2\n")
        self.assertEqual(len(self.calls()), 1)
        self.assertIn(self.files[1], self.calls()[0])

    def test_prompt_all(self):
        self.ss(input="a\n")
        for path in self.files:
            self.assertIn(path, self.calls()[0])

    def test_preview_sends_nothing(self):
        self.ss("p", "2")
        self.assertEqual(self.wait_for_call("xdg-open"), ["xdg-open %s" % self.files[1]])
        self.assertEqual([c for c in self.calls() if c.startswith("scp")], [])

    def test_preview_in_one_word(self):
        self.ss("p3")
        self.assertEqual(self.wait_for_call("xdg-open"), ["xdg-open %s" % self.files[0]])

    def test_missing_directory(self):
        result = self.dvm("ss", SHOTS_DIR=os.path.join(self.tmp, "nope"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("(set SHOTS_DIR)", result.stderr)


class Allow(Sandbox):
    def setUp(self):
        super().setUp()
        self.requests = os.path.join(self.tmp, "requests")

    def allow(self, lines, answers="", **env):
        with open(self.requests, "w") as f:
            f.write(lines)
        return self.dvm("allow", input=answers, DEVVM_SSH="fakevm", DEVVM_ALLOW_FILE=self.requests, **env)

    def network_calls(self):
        return [c for c in self.calls() if c.startswith("devvm")]

    def test_asks_for_each_host(self):
        result = self.allow("a.example.com\tfirst\nb.example.com\tsecond\n", "y\nn\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.network_calls(), ["devvm network allow a.example.com"])
        self.assertIn("not allowed: b.example.com", result.stdout)

    def test_a_host_that_is_already_allowed_is_not_asked_about(self):
        listing = os.path.join(self.tmp, "listing")
        with open(listing, "w") as f:
            f.write("allowlist\n# devvm: base.policy\n  a.example.com\n# /h/vms/x/policy\n  b.example.com\n")
        result = self.allow("a.example.com\tx\nb.example.com\ty\nc.example.com\tz\n", "y\n", STUB_NETWORK=listing)
        self.assertEqual(self.network_calls(), ["devvm network allow c.example.com"])
        self.assertIn("already allowed: a.example.com", result.stdout)
        self.assertIn("already allowed: b.example.com", result.stdout)

    def test_a_listing_that_fails_asks_about_every_host(self):
        self.allow("a.example.com\tx\n", "y\n")
        self.assertEqual(self.network_calls(), ["devvm network allow a.example.com"])

    def test_takes_the_file(self):
        self.allow("a.example.com\tx\n", "y\n")
        self.assertFalse(os.path.exists(self.requests))
        self.assertFalse(os.path.exists(self.requests + ".taken"))

    def test_skips_what_is_not_a_host_name(self):
        result = self.allow("evil.com;rm -rf ~\tx\n-o.example.com\t\nlocalhost\t\nok.example.com\tfine\n", "y\n")
        self.assertEqual(self.network_calls(), ["devvm network allow ok.example.com"])
        self.assertIn("skipped, not a host name: evil.com;rm -rf ~", result.stderr)
        self.assertIn("skipped, not a host name: -o.example.com", result.stderr)

    def test_a_wildcard_and_a_duplicate(self):
        self.allow("*.example.org\tw\na.example.com\t\na.example.com\tagain\n", "y\ny\ny\n")
        self.assertEqual(self.network_calls(), ["devvm network allow *.example.org", "devvm network allow a.example.com"])

    def test_control_characters_are_not_shown(self):
        result = self.allow("a.example.com\t\x1b[31mred\x1b[0m\n", "n\n")
        self.assertNotIn("\x1b", result.stdout + result.stderr)

    def test_no_file(self):
        result = self.dvm("allow", DEVVM_SSH="fakevm", DEVVM_ALLOW_FILE=self.requests)
        self.assertEqual(result.returncode, 0)
        self.assertIn("no requests on fakevm", result.stdout)

    def test_unreachable(self):
        result = self.allow("a.example.com\tx\n", "y\n", STUB_SSH_FAIL="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot reach fakevm over ssh (set DEVVM_SSH)", result.stderr)

    def test_the_vm_comes_from_the_remote(self):
        git(self.host, "remote", "set-url", "devvm", "somevm:/srv/repo")
        with open(self.requests, "w") as f:
            f.write("a.example.com\tx\n")
        self.dvm("allow", input="y\n", DEVVM_ALLOW_FILE=self.requests)
        self.assertEqual(self.calls()[0], "ssh somevm")

    def test_other_url_forms_and_a_missing_remote(self):
        for url, want in (("me@somevm:repo", "ssh me@somevm"), ("ssh://me@somevm:2222/srv/repo", "ssh me@somevm"),
                          ("ssh://somevm/srv/repo", "ssh somevm")):
            git(self.host, "remote", "set-url", "devvm", url)
            with open(self.requests, "w") as f:
                f.write("a.example.com\tx\n")
            self.dvm("allow", input="y\n", DEVVM_ALLOW_FILE=self.requests)
            self.assertEqual(self.calls()[0], want, url)
            open(self.log, "w").close()
        git(self.host, "remote", "remove", "devvm")
        result = self.dvm("allow", DEVVM_ALLOW_FILE=self.requests)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no git remote called devvm here", result.stderr)


LISTING = """allowlist
# devvm: layers/base.policy
  github.com
  deb.debian.org
# /home/u/.local/share/devvm/vms/abc/policy
  git-scm.com
  lore.kernel.org
  deb.debian.org
  github.com
  -evil
  git-scm.com
# /home/u/extra/team.policy
  example.org
# /home/u/.local/share/devvm/vms/abc/run/secrets.policy
  api.anthropic.com:443
"""


class Disallow(Sandbox):
    def setUp(self):
        super().setUp()
        self.listing = os.path.join(self.tmp, "listing")
        with open(self.listing, "w") as f:
            f.write(LISTING)

    def disallow(self, *args, input=""):
        return self.dvm("disallow", *args, input=input, STUB_NETWORK=self.listing)

    def network_calls(self):
        return [c for c in self.calls() if c.startswith("devvm")]

    def test_asks_about_the_vms_own_rules_only(self):
        result = self.disallow(input="n\ny\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.network_calls(), ["devvm network rm lore.kernel.org"])
        self.assertIn("kept: git-scm.com", result.stdout)
        self.assertNotIn("deb.debian.org", result.stdout)
        self.assertNotIn("example.org", result.stdout)

    def test_all_without_asking(self):
        result = self.disallow("-a")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.network_calls(), ["devvm network rm git-scm.com", "devvm network rm lore.kernel.org"])

    def test_usage(self):
        result = self.disallow("-x")
        self.assertEqual(result.returncode, 1)
        self.assertIn("usage: dvm disallow [-a]", result.stderr)

    def test_nothing_to_remove(self):
        with open(self.listing, "w") as f:
            f.write("allowlist\n# devvm: x\n  a.com\n")
        result = self.disallow("-a")
        self.assertIn("no rules of your own to remove", result.stdout)
        self.assertEqual(self.network_calls(), [])


if __name__ == "__main__":
    unittest.main()
