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


if __name__ == "__main__":
    unittest.main()
