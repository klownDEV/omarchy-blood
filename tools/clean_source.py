"""Create a local, single-commit release tree without any Git transport."""
import argparse
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def require(condition, reason):
    if not condition:
        raise SystemExit("Clean source check failed: " + reason)


def run(directory, env, *args):
    result = subprocess.run(args, cwd=directory, env=env, capture_output=True)
    require(result.returncode == 0, f"{Path(args[0]).name} {args[1]} failed (output suppressed)")
    return result.stdout


def create(target):
    target = target.absolute()
    require(not os.path.lexists(target), "destination already exists")
    require(target.parent.is_dir(), "create the parent directory first")
    require(not target.resolve().is_relative_to(ROOT / ".git"), "invalid destination")
    scanner = shutil.which("gitleaks") or str(ROOT / "build/tools/bin/gitleaks")
    require(Path(scanner).is_file(), "install Gitleaks")
    # Keep local credential helpers, hooks, global Git settings, user templates
    # and repository paths out of both the exported tree and the new Git store.
    with tempfile.TemporaryDirectory() as home:
        env = dict(PATH=str(Path(scanner).absolute().parent) + os.pathsep + os.environ["PATH"],
                   HOME=home, XDG_CONFIG_HOME=home, GIT_CONFIG_NOSYSTEM="1",
                   GIT_TERMINAL_PROMPT="0", LC_ALL="C.UTF-8", TZ="UTC")
        run(ROOT, env, sys.executable, "tools/privacy.py")
        tree = run(ROOT, env, "git", "rev-parse", "HEAD^{tree}").strip()
        address = run(ROOT, env, "git", "log", "-1", "--format=%ae").strip().decode()
        require(re.fullmatch(r"(?:[0-9]+\+)?klowndev@users\.noreply\.github\.com", address, re.I),
                "use the project no-reply identity")
        # Export a tree, not a commit. No prior commit IDs or reflogs travel.
        archive = run(ROOT, env, "git", "archive", "--format=tar", tree.decode())
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            fresh = Path(temp) / "source"
            fresh.mkdir()
            with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
                require(not tar.pax_headers and all(e.isfile() or e.isdir() for e in tar),
                        "unexpected source archive metadata")
                tar.extractall(fresh, filter="data")

            def git(*args):
                return run(fresh, env, "git", *args).strip()

            git("init", "--template=", "-b", "main")
            git("config", "user.name", "klownDEV")
            git("config", "user.email", address)
            git("add", "--all")
            require(git("write-tree") == tree, "exported files or modes differ")
            run(fresh, env, sys.executable, "tools/privacy.py", "--staged")
            git("commit", "-m", "Introduce Omarchy Blood and Blood Studio")
            require(git("rev-parse", "HEAD^{tree}") == tree, "committed tree differs")
            require(git("rev-list", "--all", "--count") == b"1", "extra commits")
            require(not git("remote"), "unexpected remote")
            require(not git("fsck", "--full", "--no-reflogs", "--unreachable"), "unused objects")
            run(fresh, env, sys.executable, "tools/privacy.py")
            require(not os.path.lexists(target), "destination already exists")
            fresh.rename(target)
    print("Clean source ready with one commit, identical files and no remotes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="a new local directory")
    try:
        create(parser.parse_args().destination)
    except (OSError, UnicodeError, tarfile.TarError):
        sys.exit("Clean source creation failed. Check dependencies and permissions.")
