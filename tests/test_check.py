"""The repository check passes on the repository and catches what must not be public."""
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check", ROOT / "scripts/check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class CheckTests(unittest.TestCase):
    def test_repository_passes(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/check.py")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_secret_and_email_patterns(self):
        self.assertTrue(check.SECRET.search("token " + "ghp" + "_abcdef"))
        self.assertTrue(check.EMAIL.search("write to someone" + "@" + "mail.test.io"))
        self.assertFalse(check.EMAIL.search("write to someone" + "@" + "example.com"))

    def test_local_paths_are_caught(self):
        self.assertTrue(check.LOCAL_PATH.search("saved in /" + "Users/someone/work"))
        self.assertFalse(check.LOCAL_PATH.search("saved in automations/job-search"))

    def test_license_allowlist_and_pins(self):
        self.assertIn("MIT", check.ALLOWED_LICENSES)
        self.assertNotIn("GPL-3.0", check.ALLOWED_LICENSES)
        self.assertEqual(check.PIN.findall("openpyxl==3.1.5\n# note\n"), [("openpyxl", "3.1.5")])

    def test_manifest_is_current(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/manifest.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_site_is_current(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts/build_site.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_template_automation_runs(self):
        spec2 = importlib.util.spec_from_file_location("t", ROOT / "templates/automation/automation_name.py")
        mod = importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(mod)
        self.assertEqual(mod.run("x"), "x")


if __name__ == "__main__":
    unittest.main()
