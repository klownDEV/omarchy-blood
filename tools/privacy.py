"""Audit source paths, metadata and staged bytes without echoing matched values."""
from pathlib import Path
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ALLOW = {
    ".gitattributes", ".gitignore", ".github/workflows/build.yml",
    "AGENTS.md", "LICENSE", "Makefile", "README.md", "Watts.js", "Watts.qml",
    "ARCHITECTURE.md", "CONTRIBUTING.md", "PROJECT_STATUS.md", "ROADMAP.md",
    "CLAUDE.md", "GEMINI.md",
    "install", "install-widget", "manifest.json", "docs/TESTING.md", "docs/USAGE.md",
    "docs/blood-moon/colors.toml", "docs/pulse.svg",
    "packaging/PKGBUILD.in", "packaging/studio.PKGBUILD.in", "tools/clean_source.py",
    "licenses/Blood.txt", "licenses/Omarchy.txt", "licenses/THIRD-PARTY-NOTICES.md",
    "licenses/UNICODE-LICENSE.txt", "tools/privacy.py", "tools/check_archive.py",
    "tools/prepare_release.py",
    "tests/studio_commands.cpp", "tests/studio_inspector.cpp", "studio/studio.pro", "studio/main.cpp", "studio/Main.qml",
    "studio/SearchBar.qml", "studio/ShortcutView.qml", "studio/DoctorView.qml",
    "studio/SystemView.qml", "studio/CommandView.qml", "studio/resources.qrc",
    "studio/i18n/sv.json", "studio/omarchy-blood-studio.desktop", "studio/studio.svg",
    "widgets/system/Activity.qml", "widgets/system/Activity.js", "widgets/system/manifest.json",
}
# Reviewed artwork and offscreen captures. No wildcard permission for images.
IMAGES = {
    "docs/blood.webp": "fd2dd7156d8e3c9db1f2fcc295b7d96579d9361d5d87ea98982ac7055bd37c72",
    "docs/studio.png": "52a62348f1bcb1b7a04dbab315856104cdee0dc0d864966e5187fa94ae25e35a",
    "docs/doctor.png": "537990b2ce8e2f1de64b0fbb191808c06089d8221ace3038c818e83305bb3530",
    "docs/shortcuts.png": "f0646adfb03eaac50fcb0ec006ecd5ec1a8a2b4f2f429d809b5b9cd7ac452dcb",
    "docs/commands.png": "7188d425836a92057149f6b5aaae9b6d53cfd9976ba64d1e836e24a2f0f04572",
    "docs/themes.png": "5120c70a34d793160ba6ef4dec4a1547624dbe85df7b9440f7de0ad01a14a349",
    "docs/battery.png": "38cece638d4834b562facc2acda32fa857ca3596c0700e469bfe296548b7c2b2",
    "docs/displays.png": "3be0de7831584784770c3bfcb49b0b28186d2e113c25c19c586c0f50a2069e6d",
    "docs/widgets.png": "19e23923e28bc74f92486e02c476300e300bda1f7e3fc39d4cdf5f6197c2ad3d",
}
# Earlier reviewed captures are accepted only in existing commits.
PREVIOUS_IMAGES = {
    "docs/studio.png": {
        "4f949f567606756bea81f7c8782a3a72ff9ff4357d84c59adf49ceabc306a4c5",
        "4ba827c130a49a7c5a088c5b154f6d67beb534853cf110bd6b82874e0f552674",
    },
    "docs/commands.png": {
        "a102f2e916e4d6c7ca81301f731f3323e1ea6740a7451890e67ec90919984c38",
    },
    "docs/themes.png": {
        "d0c8ebb13eea67edbee31ff2711b4546876941c1875508ffce2e62e0fc0938c1",
    },
    "docs/battery.png": {
        "5fe3fad1da517d020511cdd4b4a1de9d3741a8fc2a0fcc66f2ff91a9e8f93901",
    },
    "docs/displays.png": {
        "ff9f04d66d85a83cd9b15958cc0e9fe5cbc92ee771a255d439dbe2d9271ea928",
    },
}
SOURCE = re.compile(r"(?:[a-z][a-z0-9_]*\.blood|tests/[a-z][a-z0-9_]*\.(?:py|cjs|sh))")
NOREPLY = re.compile(rb"[A-Za-z0-9+._-]+@users\.noreply\.github\.com", re.I)
CHECKS = {
    "absolute home or runtime path": rb"/(?:home|Users|run/user)/[A-Za-z0-9_.-]+/|[A-Za-z]:\\Users\\",
    "private key": rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "credential URL": rb"(?i)https?://[^/\s:@]+:[^/\s@]+@",
    "hardware address": rb"(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b",
    "machine identifier": rb"(?i)\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b",
    "private network address": rb"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b",
    "personal email": rb"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    "hardware inventory": rb"(?i)\b(?:Intel\(R\)|[A]MD Ryzen|Core\(TM\)|i[3579]-[0-9]{4,5}|GeForce (?:GTX|RTX))",
    "live environment": rb"(?m)^(?:HOSTNAME|USER|SSH_AUTH_SOCK|XDG_RUNTIME_DIR|DBUS_SESSION_BUS_ADDRESS)=",
}


def fail(reason):
    raise SystemExit("Privacy check failed: " + reason + ". Values suppressed.")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, stderr=subprocess.DEVNULL)


def audit_text(data, location):
    if len(data) > 1024 * 1024 or b"\0" in data:
        fail(f"{location} is large or binary")
    try:
        data.decode("utf-8")
    except UnicodeError:
        fail(f"{location} is not UTF-8")
    for kind, pattern in CHECKS.items():
        if re.search(pattern, data):
            fail(f"{kind} in {location}")


def audit_tree(commit=None, checked=None):
    if checked is None:
        checked = set()
    raw_list = git("ls-tree", "-r", "-z", commit) if commit else git("ls-files", "-s", "-z")
    entries = raw_list.split(b"\0")
    for item in filter(None, entries):
        meta, raw = item.split(b"\t", 1)
        if commit:
            mode, kind, sha = meta.split()
            stage = b"0" if kind == b"blob" else b"1"
        else:
            mode, sha, stage = meta.split()
        name = os.fsdecode(raw)
        if name not in ALLOW and name not in IMAGES and not SOURCE.fullmatch(name):
            fail("unapproved file path in index")
        if mode not in (b"100644", b"100755") or stage != b"0":
            fail("symlink, submodule or unmerged file")
        if (name, sha) in checked:
            continue
        checked.add((name, sha))
        data = git("cat-file", "blob", sha.decode())
        if name in IMAGES:
            digest = hashlib.sha256(data).hexdigest()
            if commit and digest in PREVIOUS_IMAGES.get(name, ()):
                continue
            if digest != IMAGES[name]:
                fail("review the documentation image and its metadata")
        elif name == "licenses/THIRD-PARTY-NOTICES.md":
            # Preserve public copyright contacts verbatim. Gitleaks still scans every notice.
            expected = "59fc3a9fb2e773e1105cba26c02b9eb810f6aa316faae8fb948c393e9da29cab"
            if hashlib.sha256(data).hexdigest() != expected:
                fail("review changed third-party attribution file")
        else:
            audit_text(data, name)


def audit_identity(address):
    if not NOREPLY.fullmatch(address):
        fail("Git author or committer lacks a no-reply address")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--staged", action="store_true")
    args = parser.parse_args()
    scanner = shutil.which("gitleaks")
    if not scanner and (ROOT / "build/tools/bin/gitleaks").is_file():
        scanner = str(ROOT / "build/tools/bin/gitleaks")
    if not scanner:
        fail("install Gitleaks to check the source tree")
    checked = set()
    audit_tree(checked=checked)
    if args.staged:
        for field in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
            ident = git("var", field)
            audit_identity(ident.rsplit(b"<", 1)[-1].split(b">", 1)[0])
    else:
        for commit in git("rev-list", "--all").splitlines():
            audit_tree(commit.decode(), checked)
        for line in git("log", "--all", "--format=%ae%x09%ce").splitlines():
            for address in line.split(b"\t"):
                audit_identity(address)
        audit_text(git("log", "--all", "--format=%B"), "commit messages")
        if git("status", "--porcelain", "--untracked-files=normal").strip():
            fail("review uncommitted changes before release")
    command = [scanner, "git", "--redact", "--no-banner", "--no-color"]
    command.append("--staged" if args.staged else "--log-opts=--all")
    result = subprocess.run([*command, "."], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if result.returncode:
        fail("Gitleaks flagged the scan or could not complete")
    print("Source and privacy checks passed")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError):
        sys.exit("Privacy check could not complete. Check local Git and Gitleaks.")
