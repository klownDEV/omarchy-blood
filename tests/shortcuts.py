"""Synthetic plain-text Hyprland bindings. Never query a running compositor."""
import json
import os
from pathlib import Path
import select
import string
import subprocess
import tempfile
import unittest

BIN = Path(os.environ.get("BINARY", "build/omarchy-blood")).resolve()


def binding(mask, key, *, header="bindd", flags=None, context="", code=0, catch=False):
    first = header if flags is None else "bind\n\tflags: " + flags
    return (f"{first}\n\tmodmask: {mask}\n\tsubmap: {context}\n\tkey: {key}\n\tkeycode: {code}\n"
            f"\tcatchall: {str(catch).lower()}\n\tdescription: PRIVATE_DESCRIPTION\n"
            "\tdispatcher: PRIVATE_DISPATCHER\n\targ: PRIVATE_ARGUMENT\n\n")


class Shortcuts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {"HOME": tmp.name, "PATH": tmp.name}
        self.helper = self.root / "hyprctl"
        self.data = self.root / "test-input"
        self.data.write_text(binding(65, "S") + binding(65, "s", flags="repeat"))
        self.helper.write_text(
            '#!/bin/sh\n[ "$#" = 1 ] && [ "$1" = binds ] || exit 4\n'
            'echo PRIVATE_ERROR >&2\n/bin/cat "$HOME/test-input"\n')
        self.helper.chmod(0o700)

    def call(self, *args, data=b"", status=0):
        proc = subprocess.run([BIN, "shortcuts", *args], input=data, capture_output=True,
                              env=self.env, cwd=self.root, timeout=5)
        self.assertEqual(proc.returncode, status)
        self.assertEqual(bool(proc.stderr), bool(status))
        self.assertNotIn(b"PRIVATE_", proc.stdout + proc.stderr)
        self.assertNotIn(str(self.root).encode(), proc.stdout + proc.stderr)
        if status and args != ("--stream",):
            self.assertFalse(proc.stdout)
        return proc.stdout.decode()

    def report(self, text, *flags):
        return json.loads(self.call("--stdin", "--json", *flags, data=text.encode()))

    def test_summary_is_opt_in_for_chords(self):
        expected = {"total": 2, "skipped": 0, "possible_overlaps": 1, "groups": []}
        self.assertEqual(json.loads(self.call("--json")), expected)
        self.assertNotIn("SUPER", self.call())
        self.assertIn("SUPER + SHIFT + S", self.call("--overlaps"))
        self.assertIn("#1, #2", self.call("--all"))
        details = self.report(self.data.read_text(), "--overlaps")
        self.assertEqual(details["groups"], [
            {"chord": "SUPER + SHIFT + S", "event": "press", "context": 0, "positions": [1, 2]}
        ])

    def test_contexts_and_new_flags(self):
        s = binding(65, "s") + binding(65, "S", header="bindrd")
        s += binding(65, "SUPER + SHIFT + S", flags="release, locked")
        s += binding(65, "S", flags="long_press") + binding(65, "S", context="PRIVATE_MODE")
        s += binding(65, "S", context="PRIVATE_MODE") + binding(65, "S", context="PRIVATE_OTHER")
        s += binding(64, "mouse:272", flags="click") + binding(64, "mouse:272", flags="drag")
        result = self.report(s.replace("\n", "\r\n"), "--overlaps")
        self.assertEqual(result["skipped"], 0)
        self.assertEqual(result["possible_overlaps"], 2)
        self.assertEqual(result["groups"], [
            {"chord": "SUPER + SHIFT + S", "event": "release", "context": 0, "positions": [2, 3]},
            {"chord": "SUPER + SHIFT + S", "event": "press", "context": 1, "positions": [5, 6]},
        ])

    def test_named_keys_and_codes_are_distinct(self):
        text = binding(64, "Q") + binding(64, "", code=24) + binding(64, "SUPER + code:24")
        text += binding(0, "XF86AudioMute") + binding(0, "mouse:272")
        result = self.report(text, "--all")
        self.assertEqual([g["chord"] for g in result["groups"]],
                         ["SUPER + Q", "SUPER + code:24", "XF86AudioMute", "mouse:272"])
        self.assertEqual(result["groups"][1]["positions"], [2, 3])
        self.assertEqual(result["possible_overlaps"], 1)

    def test_unsupported_records_are_skipped(self):
        invalid = [binding(0, "bad value"), binding(64, "T", catch=True), binding(2, "T"),
                   binding(64, "T", flags="unknown"), binding(64, "T", flags="ignore_mods"),
                   binding(64, "T", flags="submap_universal"), binding(0, "code:0"),
                   binding(0, "T\x1b[31m"), binding(0, ""), binding(0, "", code=65536)]
        result = self.report("".join(invalid), "--all")
        self.assertEqual(result, {"total": len(invalid), "skipped": len(invalid),
                                  "possible_overlaps": 0, "groups": []})

    def test_search_is_explicit_and_filters_the_groups_only(self):
        source = self.data.read_text() + binding(64, "S") + binding(64, "Q") + binding(4, "XF86AudioMute")
        report = self.report(source, "--search", "win + s")
        self.assertEqual([x["chord"] for x in report["groups"]], ["SUPER + S", "SUPER + SHIFT + S"])
        self.assertEqual((report["total"], report["possible_overlaps"]), (5, 1))
        exact = self.report(source, "--search", "=super+s")
        self.assertEqual([x["positions"] for x in exact["groups"]], [[3]])
        self.assertEqual(self.report(source, "--overlaps", "--search", "=super+s")["groups"], [])
        self.assertEqual(self.report(source, "--search", "=s shift win")["groups"][0]["positions"], [1, 2])
        overlap = self.report(source, "--overlaps", "--search", "s")
        self.assertEqual([g["positions"] for g in overlap["groups"]], [[1, 2]])
        self.assertEqual(self.report(source, "--search", "control mute")["groups"][0]["positions"], [5])
        self.assertEqual(self.report(source, "--search", "PRIVATE_DESCRIPTION")["groups"], [])
        self.assertIn("No matching shortcuts", self.call("--search", "escape"))

    def test_stream_uses_one_redacted_snapshot(self):
        self.data.write_text(self.data.read_text() + binding(64, "R") + binding(64, "mouse:272"))
        with subprocess.Popen([BIN, "shortcuts", "--stream"], env=self.env, cwd=self.root,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            def receive():
                self.assertTrue(select.select([proc.stdout], [], [], 3)[0])
                line = proc.stdout.readline()
                self.assertNotIn(b"PRIVATE_", line)
                return json.loads(line)

            try:
                self.assertEqual(receive(), json.loads(self.call("--all", "--json")))
                self.helper.unlink()
                for term, expected in [(b"super+r", [1]), (b"Mouse:", [2]), (b"S", [0]), (b"=S", []),
                                       (b"bad", []), (b"", [0, 1, 2])]:
                    proc.stdin.write(term + b"\n")
                    proc.stdin.flush()
                    self.assertEqual(receive(), expected)
                proc.stdin.close()
                self.assertEqual(proc.wait(timeout=3), 0)
                self.assertFalse(proc.stderr.read())
            finally:
                if proc.poll() is None:
                    proc.kill()

    def test_search_options_and_stream_limits(self):
        for args in [("--search",), ("--search", " "), ("--search", "a" * 1025),
                     ("--search", "S", "--search", "R"), ("--stream", "--stdin"),
                     ("--stream", "--json"), ("--stream", "--overlaps")]:
            self.call(*args, status=2)
        for data in (b"a" * 1025, b"\xff\n"):
            self.assertEqual(len(self.call("--stream", data=data, status=2).splitlines()), 1)

    def test_stream_can_return_every_supported_index(self):
        self.data.write_text("".join(binding(64, "", code=i) for i in range(1, 8193)))
        output = self.call("--stream", data=b"super\n=super+code:8192\n\n")
        catalog, matches, exact, reset = map(json.loads, output.splitlines())
        self.assertEqual(len(catalog["groups"]), 8192)
        self.assertEqual(matches, list(range(8192)))
        self.assertEqual(exact, [8191])
        self.assertEqual(reset, matches)

    def test_mixed_legacy_and_named_flags(self):
        pairs = [(m, k) for m in [64, 65, 68, 72, 76, 73, 69, 77, 5] for k in string.ascii_uppercase][:231]
        text = "".join(binding(m, k, flags="" if i % 2 else None) for i, (m, k) in enumerate(pairs))
        self.assertEqual(self.report(text)["possible_overlaps"], 0)
        text += binding(65, "S") + binding(65, "S", flags="release")
        text += binding(65, "S", context="PRIVATE_MODE") + binding(65, "S", context="PRIVATE_OTHER")
        text += binding(65, "SUPER + SHIFT + S") + binding(68, "J")
        r = self.report(text, "--overlaps")
        self.assertEqual((r["total"], r["possible_overlaps"], r["skipped"]), (237, 2, 0))
        self.assertEqual([g["chord"] for g in r["groups"]], ["SUPER + SHIFT + S", "SUPER + CTRL + J"])

    def test_errors_are_generic(self):
        for flags in [("--unknown",), ("--all", "--overlaps"), ("--json", "--json")]:
            self.call(*flags, status=2)
        self.assertIn("--overlaps", self.call("--help"))
        self.helper.write_text("#!/bin/sh\necho PRIVATE_ERROR >&2\nexit 3\n")
        self.call(status=1)
        self.helper.unlink()
        self.call("--json", status=1)
        self.assertEqual(self.report("")["total"], 0)
        for data in [b"PRIVATE_ERROR", b"garbage\xff", b"a" * 4194305, b"bind\n" * 8193]:
            self.call("--stdin", "--json", data=data, status=1)


if __name__ == "__main__":
    unittest.main()
