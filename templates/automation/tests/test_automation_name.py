import importlib.util
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("automation_name", HERE / "automation_name.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class AutomationTests(unittest.TestCase):
    def test_run_returns_text(self):
        self.assertEqual(mod.run("x"), "x")


if __name__ == "__main__":
    unittest.main()
