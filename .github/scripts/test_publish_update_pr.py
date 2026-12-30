import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("publish-update-pr.sh").resolve()


class PublishUpdateTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.origin = self.root / "origin"
        self.repo.mkdir()
        self.env = dict(os.environ, DEFAULT_BRANCH="master",
                        GITHUB_REPOSITORY="example/appstore", GH_TOKEN="test-only",
                        GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="1",
                        FAKE_GH_LOG=str(self.root / "gh.log"), FAKE_GH_HEADS="")
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.env["PATH"] = str(self.bin) + os.pathsep + self.env["PATH"]
        fake = self.bin / "gh"
        fake.write_text("#!/bin/sh\nif [ \"$2\" = list ]; then printf '%s\\n' \"$FAKE_GH_HEADS\"; exit 0; fi\nprintf '%s\\n' \"$*\" >> \"$FAKE_GH_LOG\"\n")
        fake.chmod(0o755)
        self.git("init", "--bare", str(self.origin))
        self.git("init", "-b", "master")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        (self.repo / "package").write_text("old")
        self.git("add", "package")
        self.git("commit", "-m", "baseline")
        self.git("remote", "add", "origin", str(self.origin))
        self.git("push", "origin", "master")
        self.base = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env, text=True, stderr=subprocess.DEVNULL)

    def stage(self):
        (self.repo / "package").write_text("new")
        self.git("add", "package")

    def publish(self):
        return subprocess.run(["bash", str(SCRIPT), "checkmate", "Update Checkmate"],
                              cwd=self.repo, env=self.env, capture_output=True, text=True)

    def test_no_diff(self):
        self.assertEqual(self.publish().returncode, 0)
        self.assertFalse((self.root / "gh.log").exists())

    def test_open_pr_skipped(self):
        self.stage()
        self.env["FAKE_GH_HEADS"] = "automation/update-checkmate-1-1"
        self.assertEqual(self.publish().returncode, 0)
        self.assertFalse((self.root / "gh.log").exists())
        self.assertEqual(self.git("rev-parse", "HEAD").strip(), self.base)

    def test_pushes_only_candidate_branch(self):
        self.stage()
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        refs = self.git("ls-remote", "origin")
        self.assertIn(self.base + "\trefs/heads/master", refs)
        self.assertIn("refs/heads/automation/update-checkmate-42-1", refs)
        self.assertIn("pr create", (self.root / "gh.log").read_text())

    def test_concurrent_default_change_refused(self):
        self.stage()
        self.git("commit", "-m", "unrelated")
        self.git("push", "origin", "master")
        self.git("reset", "--soft", self.base)
        self.assertNotEqual(self.publish().returncode, 0)
        self.assertFalse((self.root / "gh.log").exists())


if __name__ == "__main__":
    unittest.main()
