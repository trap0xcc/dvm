"""Scratch repositories and stand-ins for ssh, scp, devvm and xdg-open, for the tests."""

import os
import shutil
import stat
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DVM = os.path.join(ROOT, "dvm")
HOOK = os.path.join(ROOT, "hooks", "post-receive")

GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.org",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.org",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}

# ssh runs the command here (the "VM" is this machine), unless STUB_SSH_FAIL says it cannot be
# reached. The others only write what they were given to the log.
STUBS = {
    "ssh": '#!/bin/sh\necho "ssh $1" >> "$STUB_LOG"\n[ -z "$STUB_SSH_FAIL" ] || exit 255\nshift\nexec sh -c "$1"\n',
    "scp": '#!/bin/sh\necho "scp $*" >> "$STUB_LOG"\n',
    "xdg-open": '#!/bin/sh\necho "xdg-open $*" >> "$STUB_LOG"\n',
    "devvm": '#!/bin/sh\n[ "$1 $2" = "network rm" ] || [ "$1 $2" = "network allow" ] && { echo "devvm $*" >> "$STUB_LOG"; exit 0; }\n[ "$1" = network ] && [ -n "$STUB_NETWORK" ] && { cat "$STUB_NETWORK"; exit 0; }\nexit 1\n',
}


def git(repo, *args, check=True, input=None):
    result = subprocess.run(
        ["git", "-C", repo, *args],
        env={**os.environ, **GIT_ENV},
        capture_output=True,
        text=True,
        input=input,
    )
    if check and result.returncode:
        raise AssertionError("git %s failed: %s" % (" ".join(args), result.stderr))
    return result.stdout.strip()


def commit(repo, subject, name=None, text=None):
    """One commit that changes a file (its own, unless name says which)."""
    name = name or subject.split(":")[0].replace(" ", "-") + ".txt"
    with open(os.path.join(repo, name), "a") as f:
        f.write(text if text is not None else subject + "\n")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", subject)
    return git(repo, "rev-parse", "HEAD")


class Sandbox(unittest.TestCase):
    """A VM repository with a few branches, and a host clone of it with the remote named devvm."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.mkdir(self.home)
        self.log = os.path.join(self.tmp, "calls")
        open(self.log, "w").close()

        bindir = os.path.join(self.tmp, "bin")
        os.mkdir(bindir)
        for name, body in STUBS.items():
            path = os.path.join(bindir, name)
            with open(path, "w") as f:
                f.write(body)
            os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)

        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("DEVVM_", "SHOTS_"))}
        self.env.update(GIT_ENV)
        self.env.update(HOME=self.home, PATH=bindir + os.pathsep + os.environ["PATH"], STUB_LOG=self.log, STUB_SSH_FAIL="", STUB_NETWORK="")

        self.vm = os.path.join(self.tmp, "vm")
        os.mkdir(self.vm)
        git(self.vm, "init", "-q", "-b", "master")
        commit(self.vm, "base: start", "file.txt")
        git(self.vm, "branch", "rebase-target")
        self.vm_branch("10-notes", "master", "notes: add a page")
        self.vm_branch("20-more", "10-notes", "more: add more")
        self.vm_branch("30-solo", "master", "solo: add one thing")
        git(self.vm, "branch", "1.1.x", "master")
        git(self.vm, "checkout", "-q", "--detach", "rebase-target")

        self.host = os.path.join(self.tmp, "host")
        git(self.tmp, "clone", "-q", "-o", "devvm", self.vm, self.host)
        git(self.host, "checkout", "-q", "master")

    def vm_branch(self, name, start, *subjects):
        git(self.vm, "checkout", "-q", "-b", name, start)
        for subject in subjects:
            commit(self.vm, subject)

    def dvm(self, *args, input="", cwd=None, **env):
        """Run dvm in the host checkout; returns the finished process (text, stdout and stderr)."""
        return subprocess.run(
            [DVM, *args],
            cwd=cwd or self.host,
            env={**self.env, **env},
            input=input,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def calls(self):
        with open(self.log) as f:
            return f.read().splitlines()

    def wait_for_call(self, prefix, seconds=3):
        end = time.time() + seconds
        while time.time() < end:
            found = [c for c in self.calls() if c.startswith(prefix)]
            if found:
                return found
            time.sleep(0.05)
        return []
