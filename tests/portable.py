"""Exercise both verified archives through their actual installation entry points."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile


def check(archives):
    with tempfile.TemporaryDirectory(prefix="portable test ") as tmp:
        base = Path(tmp)
        home = base / "demo"
        home.mkdir()
        bindir = home / ".local/bin"
        env = dict(PATH=f"{bindir}:/usr/bin:/bin", LC_ALL="C.UTF-8", HOME=str(home),
                   XDG_CONFIG_HOME=str(home / ".config"), XDG_CACHE_HOME=str(home / ".cache"),
                   XDG_STATE_HOME=str(home / ".local/state"), XDG_RUNTIME_DIR=str(home / "run"))
        (home / "run").mkdir(mode=0o700)

        def run(*cmd, cwd=home, timeout=30):
            result = subprocess.run(cmd, check=False, cwd=cwd, env=env, capture_output=True, timeout=timeout)
            if result.returncode:
                raise SystemExit(f"Archive check failed in {Path(cmd[0]).name} ({result.returncode})")
            return result.stdout

        for studio, archive in enumerate(archives):
            run(sys.executable, "tools/check_archive.py", *(["--studio"] if studio else []),
                archive.resolve(), cwd=Path.cwd())
            unpack = base / ("studio" if studio else "cli")
            with tarfile.open(archive, "r:gz") as tar:
                tar.extractall(unpack, filter="data")
            folder, = unpack.iterdir()
            palette = run("./omarchy-blood", "theme", "preview", "./docs/blood-moon/colors.toml", cwd=folder)
            if b"accent #ff5468" not in palette or b"15.67:1" not in palette:
                raise SystemExit("Portable Blood Moon preview differs from the README")
            run("./install", "--dry-run", cwd=folder)
            run("./install", cwd=folder)
            # The newly installed programs must work without the archive.
            shutil.rmtree(unpack)
            if run("omarchy-blood", "--version") != run(Path("build/omarchy-blood").resolve(), "--version"):
                raise SystemExit("Installed CLI does not match the release")
            if studio:
                run("omarchy-blood-studio", "--check-runtime")
                run("desktop-file-validate", home / ".local/share/applications/omarchy-blood-studio.desktop")
            elif (bindir / "omarchy-blood-studio").exists():
                raise SystemExit("CLI-only installation included Studio")
            env["BINARY"] = str(bindir / "omarchy-blood")
            for suite in ("cli", "commands", "doctor", "shortcuts", "system", "monitors", "themes"):
                run(sys.executable, f"tests/{suite}.py", cwd=Path.cwd(), timeout=90)
            print("Installed archive passed all CLI suites" + (" and Studio checks" if studio else ""))
        run("omarchy-blood-uninstall", "--dry-run")
        run("omarchy-blood-uninstall")
        if any(f.is_file() or f.is_symlink() for f in (home / ".local").rglob("*")):
            raise SystemExit("Managed installation left files behind")
        print("Portable upgrade and removal passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cli", type=Path)
    parser.add_argument("studio", type=Path)
    args = parser.parse_args()
    check([args.cli, args.studio])
