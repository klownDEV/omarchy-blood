"""Compare stock palettes and template expansion in isolated, empty user directories."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile

base = Path(os.environ.get("OMARCHY_PATH") or "/usr/share/omarchy")
cli = Path("build/omarchy-blood").resolve()
templates = sorted(p.stem for p in (base / "default/themed").glob("*.tpl"))
palettes = sorted((base / "themes").glob("*/colors.toml"))
if not templates or not palettes:
    raise SystemExit("Omarchy stock templates and palettes required")
count = 0
for palette in palettes:
    slug = palette.parent.name
    with tempfile.TemporaryDirectory() as home:
        env = dict(HOME=home, XDG_STATE_HOME=home + "/.local/state", XDG_CONFIG_HOME=home + "/.config",
                   PATH=f"{base}/bin:/usr/bin:/bin", OMARCHY_PATH=str(base), LC_ALL="C")
        out = Path(home) / ".local/state/omarchy/current/next-theme"
        out.mkdir(parents=True)
        for name in ("colors.toml", "light.mode"):
            if (palette.parent / name).is_file():
                shutil.copyfile(palette.parent / name, out / name)

        def run(*cmd):
            return subprocess.check_output(cmd, env=env, timeout=10)

        expected = run("omarchy-theme-color", "--file", palette, "--all")
        if expected != run(cli, "theme", "colors", slug):
            raise SystemExit(f"{slug} has a different resolved palette")
        run("omarchy-theme-set-templates")
        actual = json.loads(run(cli, "theme", "bundle", slug))
        if sorted(actual) != templates:
            raise SystemExit(f"{slug} has different output filenames")
        for name in templates:
            if (out / name).read_bytes() != actual[name].encode():
                raise SystemExit(f"Template mismatch in {slug} / {name}")
            count += 1
print(f"{len(palettes)} stock palettes and {count} rendered files match Omarchy byte-for-byte")
