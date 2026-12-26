"""Check redaction and allowlist enforcement in a disposable, offline repo."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    repo = Path(tmp)
    (repo / "tools").mkdir()
    (repo / "tools/privacy.py").write_bytes((root / "tools/privacy.py").read_bytes())
    # Stub only the external scanner here. The real scan is a separate make target.
    stub = repo / "gitleaks"
    stub.write_text("#!/bin/sh\nexit 0\n")
    stub.chmod(0o755)
    env = {"HOME": tmp, "PATH": tmp + os.pathsep + os.environ["PATH"],
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}

    def git(*args):
        subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True)

    def verify(expected):
        result = subprocess.run([sys.executable, "tools/privacy.py", "--staged"], cwd=repo,
                                env=env, text=True, capture_output=True)
        if (result.returncode == 0) != expected or "PRIVATE_FIXTURE" in result.stdout + result.stderr:
            raise SystemExit("Unexpected privacy check result")

    git("init", "-b", "main")
    git("config", "user.name", "Example")
    git("config", "user.email", "example" + "@users.noreply.github.com")
    (repo / "README.md").write_text("Portable documentation\n")
    git("add", "README.md")
    (repo / "docs").mkdir()
    cover = repo / "docs/blood.webp"
    cover.write_bytes((root / "docs/blood.webp").read_bytes())
    git("add", "docs/blood.webp")
    verify(True)
    cover.write_bytes(cover.read_bytes() + b"PRIVATE_FIXTURE")
    git("add", "docs/blood.webp")
    verify(False)
    git("rm", "-f", "docs/blood.webp")
    verify(True)
    for value in ["/" + "home/PRIVATE_FIXTURE/project", "PRIVATE_FIXTURE" + "@example.org",
                  "PRIVATE_FIXTURE " + "192." + "168.0.5"]:
        (repo / "README.md").write_text(value)
        git("add", "README.md")
        verify(False)
    (repo / "README.md").write_text("Portable documentation\n")
    git("add", "README.md")
    git("config", "user.email", "PRIVATE_FIXTURE" + "@example.org")
    verify(False)
    git("config", "user.email", "example" + "@users.noreply.github.com")
    (repo / "PRIVATE_FIXTURE.env").write_text("example")
    git("add", "PRIVATE_FIXTURE.env")
    verify(False)
print("Privacy regression checks passed")
