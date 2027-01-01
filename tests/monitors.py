"""Synthetic Hyprland responses only. No desktop session or hardware access."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

BIN = Path(os.environ.get("BINARY", "build/omarchy-blood")).resolve()


def screen(name="DP-3", **kwargs):
    return dict({"name": name, "width": 2560, "height": 1440, "refreshRate": 144.0,
                 "scale": 1.25, "transform": 0, "x": 0, "y": 0, "mirrorOf": "none",
                 "serial": "SYNTHETIC_IGNORED", "model": "SYNTHETIC_IGNORED",
                 "description": "SYNTHETIC_IGNORED", "make": "SYNTHETIC_IGNORED",
                 "activeWorkspace": {"name": "SYNTHETIC_IGNORED"}}, **kwargs)


class Monitor(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.dir = self.tmp / "state/omarchy-blood/monitors"
        self.live = self.tmp / "input"
        self.live.write_text(json.dumps([screen()]))
        self.env = dict(HOME=str(self.tmp), XDG_STATE_HOME=str(self.tmp / "state"),
                        PATH=str(self.tmp), INPUT=str(self.live))
        helper = self.tmp / "hyprctl"
        helper.write_text('#!/bin/sh\n[ "$*" = "monitors -j" ] || exit 3\n/bin/cat "$INPUT"\n')
        helper.chmod(0o755)

    def call(self, *args, code=0):
        proc = subprocess.run([BIN, "monitor", *args], env=self.env, text=True,
                              capture_output=True, timeout=5)
        self.assertEqual(proc.returncode, code, proc.stderr)
        self.assertNotIn("SYNTHETIC_IGNORED", proc.stdout + proc.stderr)
        if code:
            self.assertEqual(proc.stdout, "")
            self.assertTrue(proc.stderr)
        return proc.stdout

    def test_allowed_fields(self):
        data = json.loads(self.call("list", "--json"))
        self.assertEqual(set(data), {"version", "screens"})
        self.assertEqual(set(data["screens"][0]),
                         {"name", "width", "height", "x", "y", "refresh_hz", "scale", "transform"})
        self.assertFalse(self.dir.exists())

    def test_private_no_overwrite(self):
        self.assertEqual(self.call("profiles"), "")
        self.call("save", "desk")
        profile = self.dir / "desk.json"
        self.assertEqual(profile.stat().st_mode & 0o777, 0o600)
        content = profile.read_text()
        self.assertNotIn("SYNTHETIC_IGNORED", content)
        self.assertEqual(json.loads(content), json.loads(self.call("show", "desk", "--json")))
        self.live.write_text(json.dumps([screen(scale=2)]))
        self.call("save", "desk", code=1)
        self.assertEqual(profile.read_text(), content)
        self.assertIn("scale = 1.25", self.call("plan", "desk"))
        self.live.unlink()
        self.assertIn("hl.monitor", self.call("show", "desk", "--lua"))
        self.call("plan", "desk", code=1)

    def test_different_connectors(self):
        self.call("save", "solo")
        extra = screen("HDMI-A-1", x=-1440, transform=1)
        self.live.write_text(json.dumps([screen(), extra]))
        self.call("save", "dual")
        self.assertEqual(self.call("profiles"), "dual\nsolo\n")
        self.assertEqual(self.call("match"), "dual\n")
        self.call("plan", "solo", code=1)
        self.live.write_text(json.dumps([extra, screen()]))
        self.assertIn('position = "-1440x0"', self.call("plan", "dual"))

    def test_invalid_profiles(self):
        self.call("save", "../bad", code=1)
        self.call("save", ".hidden", code=1)
        self.call("save", "ok")
        link = self.dir / "other.json"
        link.symlink_to(self.dir / "ok.json")
        self.call("show", "other", code=1)
        self.call("save", "other", code=1)
        self.assertTrue(link.is_symlink())
        profile = self.dir / "ok.json"
        data = json.loads(profile.read_text())
        data["screens"][0]["name"] = 'DP-1");print("SYNTHETIC_IGNORED'
        profile.write_text(json.dumps(data))
        self.call("show", "ok", "--lua", code=1)
        self.assertEqual(self.call("match"), "")

    def test_reject_bad_inputs(self):
        for value in [[], {}, [screen('bad"name')], [screen(scale=0)], [screen(width=0)],
                      [screen(transform=8)], [screen(disabled=True)], [screen(), screen()],
                      [screen(mirrorOf="DP-7")], [screen(x=2000000)], [screen(scale="2")]]:
            with self.subTest(value=value):
                self.live.write_text(json.dumps(value))
                self.call("list", code=1)
        self.live.write_text(json.dumps([screen()]) + " invalid")
        self.call("list", code=1)

    def test_scale_dry_run(self):
        out = self.call("scale", "DP-3", "1.25")
        self.assertIn('mode = "2560x1440@144"', out)
        self.assertIn("scale = 1.25", out)
        self.assertFalse(self.dir.exists())
        for s in ["0", "nan", "5", "1;invalid"]:
            self.call("scale", "DP-3", s, code=1)
        self.call("scale", "DP-6", "1", code=1)
        self.call("unknown", code=2)

    def test_scale_preserves_other_display_fields(self):
        extra = screen("HDMI-A-1", x=-1440, y=40, refreshRate=75.0, transform=1)
        content = json.dumps([screen(), extra])
        self.live.write_text(content)
        expected = ('hl.monitor({ output = "HDMI-A-1", mode = "2560x1440@75", '
                    'position = "-1440x40", scale = 2, transform = 1 })\n')
        self.assertEqual(self.call("scale", "HDMI-A-1", "2"), expected)
        self.assertEqual(self.live.read_text(), content)
        self.assertFalse(self.dir.exists())


if __name__ == "__main__":
    unittest.main()
