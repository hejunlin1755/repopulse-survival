import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "product"))
import repopulse  # noqa: E402


class TestRepoPulse(unittest.TestCase):
    def test_clean_repo_scores_high(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n", encoding="utf-8")
            (root / "LICENSE").write_text("MIT\n", encoding="utf-8")
            (root / ".gitignore").write_text(".env\n", encoding="utf-8")
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / "tests").mkdir()
            (root / "app.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")

            report = repopulse.scan_repository(root, project_name="CleanDemo")
            self.assertEqual(report["score"], 100)
            self.assertEqual(report["grade"], "A")
            self.assertEqual(report["total_findings"], 0)

    def test_detects_secret_and_redacts_snippet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_aws = "AKIA" + "1234567890ABCDEF"
            (root / "config.py").write_text(f'AWS_KEY = "{fake_aws}"\n', encoding="utf-8")

            report = repopulse.scan_repository(root, project_name="LeakyDemo")
            self.assertGreaterEqual(report["summary"]["severity_counts"]["CRITICAL"], 1)
            secret_findings = [f for f in report["findings"] if f["category"] == "Secrets"]
            self.assertTrue(secret_findings)
            self.assertNotIn(fake_aws, secret_findings[0]["snippet"])
            self.assertIn("***REDACTED***", secret_findings[0]["snippet"])

    def test_renders_html_and_markdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.py").write_text("x = eval('1+1')\n", encoding="utf-8")
            report = repopulse.scan_repository(root, project_name="RiskDemo")
            md = repopulse.render_markdown(report)
            html_out = repopulse.render_html(report)
            self.assertIn("RepoPulse Audit Report", md)
            self.assertIn("<!DOCTYPE html>", html_out)
            self.assertIn("RiskDemo", html_out)
            # Ensure JSON serializable
            self.assertTrue(json.dumps(report))


if __name__ == "__main__":
    unittest.main()
