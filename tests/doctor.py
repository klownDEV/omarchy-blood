"""Doctor only sees fixed command stubs in an empty, temporary PATH."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

BIN = Path(os.environ.get("BINARY", "build/omarchy-blood")).resolve()
SERVICES = "--no-pager --no-legend --plain --full list-units --type=service --state=failed"


class Doctor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="doctor test ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(PATH=tmp.name, HOME=tmp.name, LC_ALL="C")
        self.stub("omarchy", 'echo unexpected > "$HOME/executed"')
        self.stub("pacman", 'test "$*" = "--database --check --quiet" || exit 3')
        self.stub("df", 'test "$*" = "--output=avail --block-size=1 /" || exit 3\n'
                        "printf 'Available\\n 10737418240\\n'")
        self.stub("hyprctl", 'test "$*" = "-j configerrors" || exit 3\necho "[]"')
        self.stub("systemctl", f'test "$*" = "--system {SERVICES}" || test "$*" = "--user {SERVICES}"')

    def stub(self, name, script):
        file = self.root / name
        file.write_text('#!/bin/sh\necho PRIVATE_DIAGNOSTIC >&2\n' + script + "\n")
        file.chmod(0o700)

    def call(self, *args, status=0):
        result = subprocess.run([BIN, "doctor", *args], env=self.env, cwd=self.root,
                                text=True, capture_output=True, timeout=16)
        self.assertEqual(result.returncode, status)
        self.assertNotIn("PRIVATE_", result.stderr + result.stdout)
        self.assertNotIn(str(self.root), result.stderr + result.stdout)
        self.assertFalse((self.root / "executed").exists())
        if status == 2:
            self.assertTrue(result.stderr)
            self.assertFalse(result.stdout)
        else:
            self.assertFalse(result.stderr)
        return result.stdout

    def test_all_clear(self):
        data = json.loads(self.call("--strict", "--json"))
        self.assertEqual((data["passed"], data["review"], data["unavailable"]), (6, 0, 0))
        self.assertEqual(data["missing_tools"], [])
        self.assertEqual(data["minimum_free_mib"], 10240)
        self.assertEqual({row["id"]: row["value"] for row in data["checks"]},
                         dict(tools=0, packages=None, hyprland_errors=0, root_free_mib=10240,
                              user_services=0, system_services=0))
        self.assertTrue(all(row["status"] == "ok" for row in data["checks"]))
        self.assertEqual(self.call().count("[OK]"), 6)

    def test_findings_are_counts_only(self):
        self.stub("hyprctl", "echo '[\"PRIVATE_PATH\", \"PRIVATE_TOKEN\", \" \"]'")
        self.stub("pacman", "echo PRIVATE_PACKAGE\nexit 1")
        self.stub("df", "printf 'Tillgängligt\\n 10737418239\\n'")
        self.stub("systemctl", 'echo "PRIVATE_NAME.service loaded failed failed PRIVATE_DESCRIPTION"\n'
                               'test "$1" = --system || echo "PRIVATE_OTHER.service loaded failed failed demo"')
        report = json.loads(self.call("--json", "--strict", status=1))
        self.assertEqual((report["passed"], report["review"], report["unavailable"]), (1, 5, 0))
        self.assertEqual([x["value"] for x in report["checks"]], [0, None, 2, 10239, 1, 2])
        text = self.call()
        for tip in ("pacman -Dk", "hyprctl configerrors", "10 GiB", "systemctl --system", "systemctl --user"):
            self.assertIn(tip, text)
        self.assertEqual(self.call("--strict", status=1), text)

    def test_missing_tools_are_not_healthy(self):
        (self.root / "omarchy").chmod(0o600)
        (self.root / "systemctl").unlink()
        (self.root / "hyprctl").unlink()
        (self.root / "hyprctl").symlink_to("missing")
        data = json.loads(self.call("--json"))
        self.assertEqual(data["missing_tools"], ["omarchy", "hyprctl", "systemctl"])
        self.assertEqual((data["passed"], data["review"], data["unavailable"]), (2, 1, 3))
        self.assertIn("hyprctl", self.call("--strict", status=1))

    def test_path_resolution(self):
        self.env["PATH"] = ":.:bin:"
        data = json.loads(self.call("--json"))
        self.assertEqual((len(data["missing_tools"]), data["unavailable"]), (5, 5))
        self.env["PATH"] = str(self.root)
        (self.root / "omarchy").rename(self.root / "target")
        (self.root / "omarchy").symlink_to("target")
        self.assertEqual(json.loads(self.call("--json"))["passed"], 6)

    def test_bad_output_and_unavailable_sessions(self):
        self.stub("hyprctl", 'echo "PRIVATE_ERROR"\nexit 0')
        self.stub("df", "printf 'Available\\n123\\n456\\n'")
        self.stub("systemctl", 'test "$1" = --user || exit 1\necho "PRIVATE_BAD_ROW"')
        self.stub("pacman", "exit 127")
        report = json.loads(self.call("--json", "--strict", status=1))
        self.assertEqual((report["passed"], report["review"], report["unavailable"]), (1, 0, 5))
        for check in report["checks"][1:]:
            self.assertIsNone(check["value"])
            self.assertEqual(check["status"], "unavailable")

    def test_hung_check_does_not_skip_other_checks(self):
        self.stub("hyprctl", "exec /bin/sleep 8")
        data = json.loads(self.call("--json", "--strict", status=1))
        self.assertEqual((data["passed"], data["unavailable"]), (5, 1))
        self.assertEqual(data["checks"][2]["status"], "unavailable")

    def test_failed_or_oversized_results_cannot_look_healthy(self):
        self.stub("hyprctl", "echo '[]'\nexit 1")
        self.stub("df", "printf 'Available\\n10737418240\\n'\nexit 1")
        self.stub("systemctl", 'if test "$1" = --system; then printf "%1048577s" " "; else exit 1; fi')
        data = json.loads(self.call("--json", "--strict", status=1))
        self.assertEqual((data["passed"], data["review"], data["unavailable"]), (2, 0, 4))
        self.assertTrue(all(x["status"] == "unavailable" and x["value"] is None for x in data["checks"][2:]))

    def test_arguments_and_help_do_not_probe(self):
        self.stub("pacman", 'echo unexpected > "$HOME/executed"')
        self.assertIn("--strict", self.call("--help"))
        for args in [("--repair",), ("--strict", "--strict"), ("--json", "--json"), ("all",)]:
            self.call(*args, status=2)


if __name__ == "__main__":
    unittest.main()
