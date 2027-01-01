"""Exercise portable setup with a disposable HOME and a recording package manager."""
import fcntl
import json
import os
from pathlib import Path
import runpy
import shutil
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
NAME = "omarchy-blood"


def script(path, text):
    path.write_text("#!/bin/sh\nset -eu\n" + text + "\n")
    path.chmod(0o755)


class Setup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="setup test ")
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.home = base / "demo user"
        self.src = base / "archive"
        self.stub = base / "stubs"
        for folder in (self.home, self.src, self.stub):
            folder.mkdir()
        for name in ("install", "manifest.json", "Watts.js", "Watts.qml"):
            shutil.copy2(ROOT / name, self.src)
        shutil.copytree(ROOT / "widgets", self.src / "widgets")
        shutil.copy2(ROOT / "build" / NAME, self.src)
        self.dest = self.home / ".local"
        self.cli = self.dest / "bin" / NAME
        self.remove = self.dest / "bin/omarchy-blood-uninstall"
        self.gui = self.dest / "bin/omarchy-blood-studio"
        self.receipt = self.dest / "share/omarchy-blood/install.json"
        self.launcher = self.dest / "share/applications/omarchy-blood-studio.desktop"
        self.plugins = self.home / ".config/omarchy/plugins"
        self.env = dict(HOME=str(self.home), PATH=f"{self.stub}:/usr/bin:/bin", LC_ALL="C.UTF-8")
        script(self.stub / "pacman", '''
test "$1" = -Q && test "$2" = -- || exit 3
if test "$3" = qt6-svg && test -f "$HOME/missing"; then exit 1; fi''')
        script(self.stub / "omarchy", '''
echo "$*" >> "$HOME/calls"
case "$*" in
  'pkg add qt6-svg') test ! -f "$HOME/fail" && rm "$HOME/missing" ;;
  'plugin remove klowndev.watts --yes'|'plugin remove klowndev.system --yes')
    mv "$HOME/.config/omarchy/plugins/$3" "$HOME/$3.backup" ;;
  *) exit 4 ;;
esac''')

    def studio(self):
        script(self.src / self.gui.name, 'test "$*" = --check-runtime')
        (self.src / "studio-qt.txt").write_text("6.12\n")
        shutil.copy2(ROOT / "studio" / self.launcher.name, self.src)
        shutil.copy2(ROOT / "studio/studio.svg", self.src / "omarchy-blood-studio.svg")

    def call(self, *args, remove=False, fail=False):
        result = subprocess.run([self.remove if remove else self.src / "install", *args],
                                cwd=self.home, env=self.env, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode == 0, not fail, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn(str(self.home), result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_round_trip(self):
        self.call("--dry-run")
        self.assertEqual(list(self.home.iterdir()), [])
        profile = self.dest / "state/omarchy-blood/monitors/desk.json"
        profile.parent.mkdir(parents=True)
        profile.write_text("KEEP")
        self.call()
        self.assertEqual(self.cli.read_bytes(), (self.src / NAME).read_bytes())
        self.assertTrue(os.access(self.remove, os.X_OK))
        self.assertFalse(self.gui.exists())
        self.assertEqual(stat.S_IMODE(self.receipt.stat().st_mode), 0o600)
        self.assertNotIn(str(self.home), self.receipt.read_text())
        self.call()
        self.call("--dry-run", remove=True)
        self.assertTrue(self.cli.is_file())
        self.call(remove=True)
        self.assertFalse(any(f.exists() for f in (self.cli, self.remove, self.receipt)))
        self.assertEqual(profile.read_text(), "KEEP")
        self.call("--uninstall")
        self.assertFalse((self.home / "calls").exists())

    def test_upgrade_and_edited_files(self):
        self.studio()
        self.call("--cli")
        self.assertFalse(self.gui.exists())
        self.call()
        self.assertTrue(self.launcher.is_file())
        self.assertTrue(os.access(self.gui, os.X_OK))
        self.call("--cli", fail=True)
        original = self.launcher.read_bytes()
        self.launcher.write_text("Personal launcher")
        self.call(fail=True)
        self.call(remove=True, fail=True)
        self.assertTrue(self.cli.exists())
        self.assertEqual(self.launcher.read_text(), "Personal launcher")
        self.launcher.write_bytes(original)
        self.gui.unlink()
        self.call(remove=True)
        self.assertFalse(self.launcher.exists())

    def test_standalone_uninstaller_is_removal_only(self):
        self.call()
        help_text = self.call("--help", remove=True)
        self.assertIn("--widgets", help_text)
        self.assertNotIn("--deps", help_text)
        self.call("--cli", remove=True, fail=True)
        self.assertTrue(self.cli.is_file())

    def test_linked_source_is_never_executed(self):
        marker = self.home / "marker"
        script(self.stub / "unexpected", 'touch "$HOME/marker"')
        (self.src / NAME).unlink()
        (self.src / NAME).symlink_to(self.stub / "unexpected")
        self.call(fail=True)
        self.assertFalse(marker.exists())
        self.assertFalse(self.dest.exists())

    def test_source_bootstrap_is_opt_in_and_verified_before_extracting(self):
        (self.src / "Makefile").write_text("build:\n\tfalse\n")
        (self.src / "package.blood").touch()
        # A controlled PATH ensures this test is offline even when a compiler
        # is already installed. No real network or package manager is used.
        self.env["PATH"] = str(self.stub)
        self.env["TMPDIR"] = str(self.home)
        script(self.stub / "curl", '''
echo curl >> "$HOME/calls"
test "$1" = -q
while test "$1" != -o; do shift; done
echo "unverified" > "$2"''')
        script(self.stub / "tar", 'echo extracted >> "$HOME/calls"')
        script(self.stub / "make", 'echo built >> "$HOME/calls"')
        self.assertIn("--deps", self.call(fail=True))
        self.assertIn("130 MiB", self.call("--deps", "--dry-run"))
        self.assertFalse((self.home / "calls").exists())
        self.assertIn("checksum mismatch", self.call("--deps", fail=True))
        self.assertEqual((self.home / "calls").read_text(), "curl\n")
        self.assertFalse(self.dest.exists())
        self.assertEqual(list(self.home.glob("omarchy-blood-build-*")), [])

    def test_toolchain_pin_matches_release_workflow(self):
        setup = runpy.run_path(str(ROOT / "install"))
        workflow = (ROOT / ".github/workflows/build.yml").read_text()
        self.assertIn(setup["COMPILER"], workflow)
        self.assertIn(setup["COMPILER_SHA256"], workflow)
        self.assertEqual(setup["COMPILER_SIZE"], 136224757)

    def test_missing_dependency_is_explicit(self):
        self.studio()
        (self.home / "missing").touch()
        self.assertIn("qt6-svg", self.call(fail=True))
        self.call("--deps", "--dry-run")
        self.assertFalse((self.home / "calls").exists())
        self.assertFalse(self.dest.exists())
        self.call("--deps")
        self.assertEqual((self.home / "calls").read_text(), "pkg add qt6-svg\n")
        self.assertTrue(self.gui.exists())

    def test_failed_install_keeps_old_cli(self):
        self.call()
        before = self.receipt.read_bytes()
        self.studio()
        (self.home / "missing").touch()
        (self.home / "fail").touch()
        self.call("--deps", fail=True)
        (self.home / "missing").unlink()
        script(self.src / self.gui.name, "exit 1")
        self.assertIn("Qt 6.12", self.call(fail=True))
        self.assertFalse(self.gui.exists())
        self.assertEqual(before, self.receipt.read_bytes())
        self.assertTrue(self.cli.is_file())

    def test_only_matching_widgets_are_removed(self):
        self.call()
        folder = self.plugins / "klowndev.watts"
        folder.mkdir(parents=True)
        for name in ("manifest.json", "Watts.js", "Watts.qml"):
            shutil.copy2(self.src / name, folder)
        other = self.plugins / "klowndev.system"
        shutil.copytree(self.src / "widgets/system", other)
        self.call(remove=True, fail=True)
        self.call("--widgets", "--dry-run", remove=True)
        extra = other / "notes"
        extra.write_text("KEEP")
        self.call("--widgets", remove=True, fail=True)
        self.assertTrue(self.cli.is_file())
        self.assertFalse((self.home / "calls").exists())
        extra.unlink()
        self.call("--widgets", remove=True)
        self.assertFalse(self.cli.exists())
        self.assertFalse(folder.exists())
        self.assertTrue((self.home / "klowndev.system.backup/manifest.json").is_file())

    def test_existing_files_and_links(self):
        self.cli.parent.mkdir(parents=True)
        self.cli.write_text("KEEP")
        self.call(fail=True)
        self.assertEqual(self.cli.read_text(), "KEEP")
        self.cli.unlink()
        self.cli.symlink_to(self.home / "unused")
        self.call(fail=True)
        self.assertTrue(self.cli.is_symlink())
        self.cli.unlink()
        self.cli.parent.rmdir()
        self.cli.parent.symlink_to(self.stub, target_is_directory=True)
        self.call(fail=True)
        self.assertFalse((self.stub / NAME).exists())

    def test_receipt_is_never_a_list_of_arbitrary_paths(self):
        self.call()
        target = self.home / "keep"
        target.write_text("KEEP")
        record = json.loads(self.receipt.read_text())
        record["files"]["../keep"] = "0" * 64
        self.receipt.write_text(json.dumps(record))
        self.call("--uninstall", fail=True)
        self.assertTrue(self.cli.exists())
        self.assertEqual(target.read_text(), "KEEP")
        self.receipt.write_text("broken")
        self.call(fail=True)

    def test_reject_invalid_options_and_broken_archive(self):
        for args in (["--studio"], ["--unknown"], ["--cli", "--studio"],
                     ["--deps", "--uninstall"], ["--widgets"]):
            self.call(*args, fail=True)
        script(self.src / NAME, "echo 'wrong version'")
        self.call(fail=True)
        self.assertFalse(self.dest.exists())

    def test_reject_concurrent_run(self):
        fd = os.open(self.home, os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.call(fail=True)
            self.assertFalse(self.dest.exists())
        finally:
            os.close(fd)

    def test_rollback_after_second_write_fails(self):
        module = runpy.run_path(str(ROOT / "install"))
        self.cli.parent.mkdir(parents=True)
        self.cli.write_text("old")
        write = module["write_file"]

        def inject(path, *args, **kwargs):
            if path.name == self.gui.name:
                raise OSError("test failure")
            return write(path, *args, **kwargs)

        with patch.dict(module["apply"].__globals__, write_file=inject):
            with self.assertRaises(OSError):
                module["apply"](self.home, {module["CLI"]: b"new", module["STUDIO"]: b"new"})
        self.assertEqual(self.cli.read_bytes(), b"old")
        self.assertFalse(self.gui.exists())


if __name__ == "__main__":
    unittest.main()
