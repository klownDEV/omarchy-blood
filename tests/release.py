"""Exercise release preparation with throwaway Git repositories and no network."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import prepare_release as release


class Preparation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.public = self.folder / "public"
        self.dev = self.folder / "development"
        self.public.mkdir()
        # The full scanner runs separately in the privacy job.
        scanner = self.folder / "gitleaks"
        scanner.write_text("#!/bin/sh\nexit 0\n")
        scanner.chmod(0o755)
        self.env = release.environment(self.folder)
        self.env.update(GIT_ALLOW_PROTOCOL="file", PATH=str(self.folder) + os.pathsep + os.environ["PATH"])
        self.enterContext(patch.object(release, "PUBLIC", str(self.public)))
        self.enterContext(patch.object(release, "environment", return_value=self.env))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.git(self.public, "init", "--template=", "-b", "main")
        self.identity(self.public)
        (self.public / "tools").mkdir()
        shutil.copyfile(ROOT / "tools/privacy.py", self.public / "tools/privacy.py")
        (self.public / ".gitignore").write_text("/build/\n")
        (self.public / "package.blood").write_text('version: "0.1.0"\n')
        (self.public / "README.md").write_text("First release\n")
        self.commit(self.public, "First release")
        self.git(self.folder, "clone", "--no-local", "--template=", str(self.public), str(self.dev))
        self.identity(self.dev)
        (self.dev / "README.md").write_text("Unfinished experiment\n")
        self.intermediate = self.commit(self.dev, "Temporary work")
        self.change_version("0.2.0")

    def git(self, repo, *args):
        return subprocess.check_output(["git", *args], env=self.env, cwd=repo,
                                       stderr=subprocess.DEVNULL).strip()

    def identity(self, repo):
        self.git(repo, "config", "user.name", "klownDEV")
        self.git(repo, "config", "user.email", "klownDEV" + "@users.noreply.github.com")

    def commit(self, repo, message):
        self.git(repo, "add", "--all")
        self.git(repo, "commit", "-m", message)
        return self.git(repo, "rev-parse", "HEAD")

    def change_version(self, number, extra=""):
        (self.dev / "README.md").write_text("Reviewed update\n")
        (self.dev / "package.blood").write_text(f'version: "{number}"\n')
        # Small stand-ins exercise the real filename and checksum checks.
        (self.dev / "Makefile").write_text(
            "release-test:\n\tmkdir dist\n"
            f"\tcd dist && touch omarchy-blood-{number}-linux-x86_64.tar.gz "
            f"omarchy-blood-{number}-studio-linux-x86_64.tar.gz\n"
            "\tcd dist && for file in *.tar.gz; do sha256sum $$file > $$file.sha256; done\n"
            + extra)
        self.tip = self.commit(self.dev, "Finish development")

    def blocked(self, message):
        with self.assertRaisesRegex(release.ReleaseError, message):
            release.prepare(self.dev)
        self.assertEqual(list((self.dev / "build/releases").iterdir()), [])

    def test_two_releases_preserve_public_history_only(self):
        for version in ("0.2.0", "0.2.1"):
            with self.subTest(version=version):
                base = self.git(self.public, "rev-parse", "HEAD")
                result = release.prepare(self.dev)
                source = result / "source"
                self.assertEqual(self.git(source, "show", "-s", "--format=%P"), base)
                self.assertEqual(self.git(source, "rev-parse", "HEAD^{tree}"),
                                 self.git(self.dev, "rev-parse", "HEAD^{tree}"))
                self.assertFalse(self.git(source, "remote"))
                self.assertFalse(self.git(source, "status", "--porcelain"))
                self.assertEqual(self.git(source, "tag"), b"")
                self.assertEqual(self.git(self.public, "rev-parse", "HEAD"), base)
                for private in (self.intermediate, self.tip):
                    with self.assertRaises(subprocess.CalledProcessError):
                        self.git(source, "cat-file", "-e", private.decode())
                note = (result / "website-update.md").read_text()
                self.assertEqual(note.count(f"/releases/download/v{version}/"), 4)
                self.assertIn(f"/releases/tag/v{version}", note)
                self.assertNotIn(str(self.folder), note)
                self.assertEqual(len(list((result / "dist").iterdir())), 4)
                if version == "0.2.0":
                    self.git(self.public, "pull", "--ff-only", str(source), "main")
                    self.git(self.dev, "pull", "--no-rebase", "--no-edit", "origin", "main")
                    self.change_version("0.2.1")

    def test_reject_dirty_checkout(self):
        (self.dev / "README.md").write_text("Uncommitted work\n")
        self.blocked("working tree")

    def test_file_modes_and_reviewed_binary_are_preserved(self):
        executable = self.dev / "install"
        executable.write_text("#!/bin/sh\nexit 0\n")
        executable.chmod(0o755)
        (self.dev / "docs").mkdir()
        artwork = Path("docs/blood.webp")
        shutil.copyfile(ROOT / artwork, self.dev / artwork)
        self.commit(self.dev, "Add reviewed files")
        source = release.prepare(self.dev) / "source"
        self.assertEqual((source / artwork).read_bytes(), (ROOT / artwork).read_bytes())
        self.assertTrue(os.access(source / "install", os.X_OK))

    def test_reject_unreviewed_history(self):
        (self.dev / "README.md").write_text("/" + "home/PRIVATE_FIXTURE/temp\n")
        self.commit(self.dev, "Temporary value")
        self.change_version("0.2.1")
        self.blocked("working tree")

    def test_reject_wrong_author_identity(self):
        self.git(self.dev, "config", "user.email", "other" + "@users.noreply.github.com")
        self.blocked("no-reply identity")

    def test_reject_old_version(self):
        self.change_version("0.1.0")
        self.blocked("increase the version")

    def test_reject_missing_public_fix(self):
        (self.public / "README.md").write_text("New public change\n")
        self.commit(self.public, "Public fix")
        self.blocked("integrate")

    def test_reject_existing_release_tag(self):
        self.git(self.public, "tag", "v0.2.0")
        self.blocked("tag already exists")

    def test_recheck_public_main_after_build(self):
        build = release.build

        def race(*args):
            archives = build(*args)
            (self.public / "README.md").write_text("A new public improvement\n")
            self.commit(self.public, "Public improvement")
            return archives

        with patch.object(release, "build", side_effect=race):
            self.blocked("public main changed")

    def test_reject_failed_build(self):
        self.change_version("0.2.1", "\tfalse\n")
        self.blocked("build or tests failed")

    def test_recheck_development_after_build(self):
        build = release.build

        def race(*args):
            archives = build(*args)
            (self.dev / "README.md").write_text("Work started during the build\n")
            return archives

        with patch.object(release, "build", side_effect=race):
            self.blocked("development changed")

    def test_reject_unexpected_asset(self):
        self.change_version("0.2.1", "\ttouch dist/extra\n")
        self.blocked("unexpected download files")

    def test_reject_checksum_mismatch(self):
        self.change_version("0.2.1", "\techo test >> dist/omarchy-blood-0.2.1-linux-x86_64.tar.gz\n")
        self.blocked("checksum verification failed")


if __name__ == "__main__":
    unittest.main()
