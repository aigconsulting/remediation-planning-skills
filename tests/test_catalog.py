"""Controlli del catalogo: check_skills, file Python non tracciati, lunghezza delle SKILL."""
import importlib.util
import pathlib
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_skills", ROOT / "scripts" / "check_skills.py")
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)


class CatalogTests(unittest.TestCase):
    def test_check_skills_passes(self):
        self.assertEqual(cs.main(), 0)

    def test_cases_format_detected(self):
        path = ROOT / "remediation-planning" / "references" / "test-cases.md"
        self.assertEqual(cs.check_cases(path), [])

    def test_skill_md_short(self):
        for p in ROOT.glob("*/SKILL.md"):
            with self.subTest(p.parent.name):
                self.assertLessEqual(len(p.read_text(encoding="utf-8").splitlines()), 70)

    def test_pycache_ignored_and_untracked(self):
        self.assertIn("__pycache__/", (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines())
        r = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True)
        if r.returncode == 0:
            self.assertFalse([f for f in r.stdout.splitlines() if "__pycache__" in f or f.endswith(".pyc")])


if __name__ == "__main__":
    unittest.main()
