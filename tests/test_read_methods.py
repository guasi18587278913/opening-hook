"""Offline checks of the distributed reader, including a clean copied package."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ReaderContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / "output").mkdir(exist_ok=True)

    def run_reader(self, *args, root=ROOT, cwd=None):
        return subprocess.run(
            [sys.executable, "-B", str(root / "scripts/read_methods.py"), *args],
            cwd=cwd or root,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_default_guidance_has_no_private_workflow_prerequisite(self):
        result = self.run_reader("21", "--common")
        self.assertEqual(result.returncode, 0, result.stderr)
        notice = result.stdout.split("### 通用禁忌", 1)[0]
        self.assertIn("SKILL.md", notice)
        self.assertNotIn("creation_teacher", notice)
        self.assertIn("#### 21. 开门见山", result.stdout)

    def test_requested_methods_are_complete_ordered_and_deduplicated(self):
        result = self.run_reader("31", "10", "31")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("#### 31."), 1)
        self.assertLess(result.stdout.index("#### 31."), result.stdout.index("#### 10."))
        self.assertNotIn("#### 11.", result.stdout)
        self.assertEqual(result.stdout.count("- **来源数**："), 2)
        self.assertIn("sources/community/zsxq-45548814455282258", result.stdout)

    def test_named_sections_remain_available(self):
        result = self.run_reader("--common", "--video", "--gaps")
        self.assertEqual(result.returncode, 0, result.stderr)
        for heading in ["### 通用禁忌", "## 拍摄和剪辑上的配合", "## 缺口"]:
            self.assertIn(heading, result.stdout)
        self.assertNotIn("#### 1.", result.stdout)

    def test_invalid_requests_fail_without_returning_partial_material(self):
        for args in [(), ("0",), ("38",), ("10", "38"), ("10", "--source-json", "unused.json")]:
            with self.subTest(args=args):
                result = self.run_reader(*args)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("error:", result.stderr)

    def test_copied_public_package_works_outside_skill_directory(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "output") as directory:
            package = Path(directory) / "opening-hook"
            for name in ["scripts", "references"]:
                shutil.copytree(ROOT / name, package / name)
            result = self.run_reader("--verify", root=package, cwd=Path(directory))
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["failed"], 0)
            self.assertEqual(report["method_count"], 37)
            selected = self.run_reader("20", "--common", root=package, cwd=Path(directory))
            self.assertEqual(selected.returncode, 0, selected.stderr)
            self.assertIn("#### 20. 直接说能得到什么", selected.stdout)

    def test_corrupt_snapshot_fails_verification(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "output") as directory:
            package = Path(directory) / "opening-hook"
            for name in ["scripts", "references"]:
                shutil.copytree(ROOT / name, package / name)
            snapshot = package / "references/wiki-opening-hook.md"
            snapshot.write_text(snapshot.read_text(encoding="utf-8") + "\nChanged\n", encoding="utf-8")
            result = self.run_reader("--verify", root=package)
            self.assertEqual(result.returncode, 1)
            report = json.loads(result.stdout)
            self.assertIn("snapshot_sha256", report["failures"])


if __name__ == "__main__":
    unittest.main()
