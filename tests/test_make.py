import os
import shutil
import subprocess
import tempfile
import unittest

from helpers import DVM, ROOT


class InstallTargets(unittest.TestCase):
    def setUp(self):
        self.bindir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.bindir, True)
        self.link = os.path.join(self.bindir, "dvm")

    def make(self, target):
        return subprocess.run(
            ["make", "-s", "-C", ROOT, target, "BINDIR=" + self.bindir], capture_output=True, text=True
        )

    def test_install_links_dvm_and_can_be_repeated(self):
        for _ in range(2):
            self.assertEqual(self.make("install").returncode, 0)
            self.assertEqual(os.readlink(self.link), DVM)

    def test_uninstall_removes_the_link(self):
        self.make("install")
        result = self.make("uninstall")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("removed " + self.link, result.stdout)
        self.assertFalse(os.path.lexists(self.link))

    def test_uninstall_with_nothing_installed(self):
        result = self.make("uninstall")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("left alone", result.stdout)

    def test_uninstall_leaves_a_file_alone(self):
        with open(self.link, "w") as f:
            f.write("mine\n")
        self.assertIn("left alone", self.make("uninstall").stdout)
        self.assertTrue(os.path.isfile(self.link))

    def test_uninstall_leaves_another_checkouts_link_alone(self):
        os.symlink("/elsewhere/dvm", self.link)
        self.assertIn("left alone", self.make("uninstall").stdout)
        self.assertEqual(os.readlink(self.link), "/elsewhere/dvm")


class SkillTargets(unittest.TestCase):
    def setUp(self):
        self.skilldir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.skilldir, True)
        self.link = os.path.join(self.skilldir, "dvm-workflow")
        self.skill = os.path.join(ROOT, "skills", "dvm-workflow")

    def make(self, target):
        return subprocess.run(
            ["make", "-s", "-C", ROOT, target, "SKILLDIR=" + self.skilldir], capture_output=True, text=True
        )

    def test_skill_has_a_name_and_description(self):
        with open(os.path.join(self.skill, "SKILL.md")) as f:
            head = f.read().split("---")[1]
        self.assertIn("name: dvm-workflow", head)
        self.assertIn("description: ", head)

    def test_install_skill_links_it_and_can_be_repeated(self):
        for _ in range(2):
            self.assertEqual(self.make("install-skill").returncode, 0)
            self.assertEqual(os.readlink(self.link), self.skill)

    def test_uninstall_skill_removes_the_link(self):
        self.make("install-skill")
        result = self.make("uninstall-skill")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(os.path.lexists(self.link))

    def test_uninstall_skill_leaves_another_link_alone(self):
        os.symlink("/elsewhere/dvm-workflow", self.link)
        self.assertIn("left alone", self.make("uninstall-skill").stdout)
        self.assertEqual(os.readlink(self.link), "/elsewhere/dvm-workflow")


if __name__ == "__main__":
    unittest.main()
