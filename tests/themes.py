"""Small synthetic fixtures for the complete standalone theme command."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

BIN = Path(os.environ.get("BINARY", "build/omarchy-blood")).resolve()
PALETTE = """
bg = '#000000'
fg = "#ffffff" # legacy short names
color1 = "#ff0000"
color2 = "#00ff00"
color3 = "#ffff00"
color4 = "#0000ff"
purple = "#ff00ff"
cyan = "#00ffff"
accent = "#336699"
hyprland_active_border = "red rgba(112233ee) -45deg"
"""


class Theme(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.palette = self.root / "themes/demo/colors.toml"
        self.palette.parent.mkdir(parents=True)
        self.palette.write_text(PALETTE)
        self.tpl = self.root / "default/themed/example.tpl"
        self.tpl.parent.mkdir(parents=True)
        self.tpl.write_text("{{ background }}")
        self.env = dict(os.environ, HOME=tmp.name, OMARCHY_PATH=tmp.name)

    def call(self, *args, code=0):
        proc = subprocess.run([BIN, "theme", *map(str, args)], capture_output=True,
                              text=True, timeout=3, env=self.env)
        self.assertEqual(proc.returncode, code, proc.stderr)
        if code:
            self.assertFalse(proc.stdout)
            self.assertTrue(proc.stderr)
        return proc.stdout

    def test_preview(self):
        self.assertEqual(self.call("list"), "demo\n")
        self.assertEqual(json.loads(self.call("list", "--json")), ["demo"])
        preview = json.loads(self.call("preview", "demo", "--json"))
        self.assertEqual(len(preview["ansi"]), 16)
        self.assertEqual(json.loads(self.call("catalog")), {"demo": preview})
        self.assertEqual(preview["text_contrast"], 21)
        self.assertEqual(preview["mode"], "dark")
        self.assertEqual(preview["ansi"][5], "#ff00ff")
        self.palette.with_name("light.mode").touch()
        self.assertTrue(self.call("preview", self.palette).startswith("light "))
        self.palette.write_text(PALETTE + 'mode = "dark"\n')
        self.assertTrue(self.call("preview", "demo").startswith("dark "))

    def test_blood_moon_example(self):
        palette = Path(__file__).resolve().parents[1] / "docs/blood-moon/colors.toml"
        preview = json.loads(self.call("preview", palette, "--json"))
        self.assertEqual(preview["accent"], "#ff5468")
        self.assertEqual(len(preview["ansi"]), 16)
        self.assertAlmostEqual(preview["text_contrast"], 15.67, places=2)
        self.assertAlmostEqual(preview["accent_contrast"], 6.04, places=2)

    def test_template(self):
        self.tpl.write_text("å {{ mix background foreground 50% }} {{ mix_rgb red blue 0.5 }}\n"
                            "{{ accent_strip }} {{ accent_rgb }} {{ bright_red }}")
        expected = "å #808080 128,0,128\n336699 51,102,153 #ff3333"
        self.assertEqual(self.call("render", "demo", "example"), expected)
        self.assertEqual(json.loads(self.call("bundle", "demo")), {"example": expected})

    def test_gradient(self):
        self.tpl.write_text("{{ hypr_gradient hyprland_active_border }}|"
                            "{{ shell_gradient hyprland_active_border }}|"
                            "{{ gradient_start hyprland_inactive_border rgba(112233ee) }}")
        self.assertEqual(self.call("render", "demo", self.tpl),
                         '{ colors = { "#ff0000", "rgba(112233ee)" }, angle = -45 }|'
                         '#ff0000 rgba(112233ee) -45deg|#112233')

    def test_bad_template(self):
        for value in ["{{ unknown }}", "{{ mix red blue NaN }}", "{{", "{{ mix red green -2% }}"]:
            self.tpl.write_text("never partly rendered " + value)
            self.call("render", "demo", "example", code=1)
            self.call("bundle", "demo", code=1)
        self.call("preview", "../demo", code=1)
        self.call("render", "demo", "../example", code=1)
        self.call("preview", code=2)

    def test_malformed_palette(self):
        for bad in ['bg = "#112233"', 'bad = "#ABCDé"', 'bad = "#aa"',
                    'hyprland_inactive_border = "rgba(112233ee); bad"',
                    'extra = "red" a', 'broken', 'mode = "unknown"']:
            self.palette.write_text(PALETTE + bad)
            self.call("preview", "demo", code=1)

    def test_symlinks_and_oversized_inputs(self):
        self.tpl.unlink()
        self.tpl.symlink_to(self.palette)
        self.call("render", "demo", "example", code=1)
        self.palette.write_text("#" * 1048577)
        self.call("preview", "demo", code=1)


if __name__ == "__main__":
    unittest.main()
