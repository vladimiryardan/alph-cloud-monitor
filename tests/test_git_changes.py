"""Isolated acceptance tests for Git change detection."""

import subprocess
import sys
import tempfile
import unittest

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from git_changes import detect_changes


class GitChangeTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)

        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test Runner")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", "/dev/null")

        self.write("tracked.py", "original\n")
        self.write("rename.py", "rename me\n")
        self.write("delete.py", "delete me\n")
        self.write(".gitignore", "build/\n.env\n")

        self.git("add", ".")
        self.git("commit", "-qm", "Initial fixture")

        self.base = self.git(
            "rev-parse", "HEAD"
        ).strip()

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args],
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    def write(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def detect(self, base=None):
        return detect_changes(self.repo, base=base)

    def test_clean_repository(self):
        self.assertEqual(self.detect()["changed"], [])

    def test_unstaged_change(self):
        self.write("tracked.py", "modified\n")
        self.assertEqual(
            self.detect()["unstaged"], ["tracked.py"]
        )

    def test_staged_change(self):
        self.write("tracked.py", "modified\n")
        self.git("add", "tracked.py")

        self.assertEqual(
            self.detect()["staged"], ["tracked.py"]
        )

    def test_untracked_file(self):
        self.write("new.py", "new\n")
        self.assertEqual(
            self.detect()["untracked"], ["new.py"]
        )

    def test_ignored_files(self):
        self.write("build/report.json", "{}")
        self.write(".env", "EXAMPLE=value\n")

        self.assertEqual(self.detect()["changed"], [])

    def test_unstaged_deletion(self):
        (self.repo / "delete.py").unlink()

        self.assertIn(
            "delete.py", self.detect()["unstaged"]
        )

    def test_staged_deletion(self):
        self.git("rm", "delete.py")

        self.assertIn(
            "delete.py", self.detect()["staged"]
        )

    def test_staged_rename(self):
        self.git("mv", "rename.py", "renamed.py")

        self.assertEqual(
            set(self.detect()["staged"]),
            {"rename.py", "renamed.py"}
        )

    def test_unstaged_rename(self):
        (self.repo / "rename.py").rename(
            self.repo / "renamed.py"
        )

        self.assertEqual(
            set(self.detect()["changed"]),
            {"rename.py", "renamed.py"}
        )

    def test_filename_with_spaces(self):
        self.write("folder/my file.py", "example\n")

        self.assertIn(
            "folder/my file.py",
            self.detect()["untracked"]
        )

    def test_duplicate_prevention(self):
        self.write("tracked.py", "staged\n")
        self.git("add", "tracked.py")
        self.write("tracked.py", "unstaged\n")

        result = self.detect()

        self.assertIn("tracked.py", result["staged"])
        self.assertIn("tracked.py", result["unstaged"])
        self.assertEqual(result["changed"], ["tracked.py"])

    def test_committed_changes(self):
        self.write("tracked.py", "committed\n")
        self.git("add", "tracked.py")
        self.git("commit", "-qm", "Modify tracked file")

        self.assertEqual(self.detect()["changed"], [])

        self.assertEqual(
            self.detect(self.base)["committed"],
            ["tracked.py"]
        )

    def test_combined_changes(self):
        self.write("committed.py", "committed\n")
        self.git("add", "committed.py")
        self.git("commit", "-qm", "Committed change")

        self.write("tracked.py", "staged\n")
        self.git("add", "tracked.py")

        self.write("rename.py", "unstaged\n")
        self.write("untracked.py", "untracked\n")

        self.assertEqual(
            set(self.detect(self.base)["changed"]),
            {
                "committed.py",
                "tracked.py",
                "rename.py",
                "untracked.py",
            }
        )

    def test_invalid_base(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.detect("nonexistent-reference")

    def test_read_only_detection(self):
        self.write("tracked.py", "modified\n")
        self.write("new.py", "new\n")

        before = self.git("status", "--porcelain")
        head = self.git("rev-parse", "HEAD")

        self.detect()

        self.assertEqual(
            self.git("status", "--porcelain"), before
        )
        self.assertEqual(
            self.git("rev-parse", "HEAD"), head
        )


if __name__ == "__main__":
    unittest.main()
