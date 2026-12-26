"""Verify distributable files without extracting or printing archive contents."""
import argparse
import hashlib
from pathlib import Path
import re
import tarfile

ROOT = Path(__file__).resolve().parents[1]
COMMON = {
    "omarchy-blood": "build/omarchy-blood",
    "install": "install",
    "install-widget": "install-widget",
    "manifest.json": "manifest.json",
    "Watts.js": "Watts.js",
    "Watts.qml": "Watts.qml",
    "widgets/system/manifest.json": "widgets/system/manifest.json",
    "widgets/system/Activity.js": "widgets/system/Activity.js",
    "widgets/system/Activity.qml": "widgets/system/Activity.qml",
    "LICENSE": "LICENSE",
    "README.md": "README.md",
    "docs/TESTING.md": "docs/TESTING.md",
    "docs/USAGE.md": "docs/USAGE.md",
    "docs/blood.webp": "docs/blood.webp",
    "docs/pulse.svg": "docs/pulse.svg",
    "docs/blood-moon/colors.toml": "docs/blood-moon/colors.toml",
    "docs/studio.png": "docs/studio.png",
    "docs/doctor.png": "docs/doctor.png",
    "docs/shortcuts.png": "docs/shortcuts.png",
    "docs/commands.png": "docs/commands.png",
    "docs/themes.png": "docs/themes.png",
    "docs/battery.png": "docs/battery.png",
    "docs/displays.png": "docs/displays.png",
    "docs/widgets.png": "docs/widgets.png",
    "licenses/Blood.txt": "licenses/Blood.txt",
    "licenses/Omarchy.txt": "licenses/Omarchy.txt",
    "licenses/UNICODE-LICENSE.txt": "licenses/UNICODE-LICENSE.txt",
    "licenses/THIRD-PARTY-NOTICES.md": "licenses/THIRD-PARTY-NOTICES.md",
}
STUDIO = {
    "studio-qt.txt": "build/studio-qt.txt",
    "omarchy-blood-studio": "build/omarchy-blood-studio",
    "omarchy-blood-studio.desktop": "studio/omarchy-blood-studio.desktop",
    "omarchy-blood-studio.svg": "studio/studio.svg",
}


def require(ok, reason):
    if not ok:
        raise SystemExit("Archive check failed: " + reason)


def verify(path, version, desktop):
    checksum = path.with_suffix(path.suffix + ".sha256").read_text().strip()
    require(checksum == hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name, "checksum")
    allowed = dict(COMMON)
    if desktop:
        allowed.update(STUDIO)
    prefix = f"omarchy-blood-{version}/"
    with tarfile.open(path, "r:gz") as archive:
        for entry in archive:
            require(entry.name.startswith(prefix), "unexpected root")
            name = entry.name[len(prefix):]
            require(name in allowed, "unexpected or repeated file")
            source = ROOT / allowed.pop(name)
            require(entry.isfile() and not entry.pax_headers, "non-regular file or extended attributes")
            require(not (entry.uid or entry.gid or entry.uname or entry.gname or entry.mtime), "host metadata")
            require(entry.size == source.stat().st_size and entry.size <= 32 * 1024 * 1024, "file size")
            require(entry.mode == (0o755 if name in ("omarchy-blood", "omarchy-blood-studio", "install", "install-widget")
                                   else 0o644), "file mode")
            data = archive.extractfile(entry).read()
            require(data == source.read_bytes(), "content differs from the reviewed build")
            if name in ("omarchy-blood", "omarchy-blood-studio"):
                require(data.startswith(b"\x7fELF"), "unexpected executable format")
                if name == "omarchy-blood-studio":
                    qt = (ROOT / STUDIO["studio-qt.txt"]).read_bytes().strip()
                    require(re.fullmatch(rb"6\.[0-9]+", qt) and b"Qt_" + qt + b"\0" in data,
                            "Qt runtime series differs from the Studio binary")
                require(not re.search(rb"/(?:home|Users|run/user)/[^/\x00]+/", data), "local path in binary")
                for private in [Path.home(), ROOT]:
                    if len(str(private)) > 1:
                        require(str(private).encode() not in data, "local directory in binary")
    require(not allowed, "missing files")
    print("Archive content, modes, checksum and metadata verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--studio", action="store_true")
    args = parser.parse_args()
    version = re.search(r'version: "([0-9.]+)"', (ROOT / "package.blood").read_text()).group(1)
    verify(args.archive, version, args.studio)
