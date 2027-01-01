"""Check local links, artwork, versions and the contributor handoff."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import struct
import subprocess
from xml.etree import ElementTree
import zlib

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text()
version = json.loads((ROOT / "manifest.json").read_text())["version"]
for edition in ("", "-studio"):
    if f"omarchy-blood-{version}{edition}-linux-x86_64.tar.gz" not in README:
        raise SystemExit("README archive names must match the current version")
if f"cd omarchy-blood-{version}" not in README:
    raise SystemExit("README extraction example is stale")

handoff = ("PROJECT_STATUS.md", "CONTRIBUTING.md", "ARCHITECTURE.md", "ROADMAP.md")
agent_guide = (ROOT / "AGENTS.md").read_text()
if any(f"]({name})" not in agent_guide for name in handoff):
    raise SystemExit("Link every handoff document from AGENTS.md")
for name in ("CLAUDE.md", "GEMINI.md"):
    if (ROOT / name).read_text().strip() not in ("@AGENTS.md", "@./AGENTS.md"):
        raise SystemExit(f"Use AGENTS.md as the shared instructions in {name}")
if f"## Handoff for {version}" not in (ROOT / "PROJECT_STATUS.md").read_text().splitlines():
    raise SystemExit("Refresh the project status for this source version")


def tool_pins(text):
    return re.findall(
        r"(https://github\.com/(?:anomalyco/blood|gitleaks/gitleaks)/releases/download/\S+)"
        r" -o (\S+)\s+echo '([a-f0-9]{64})  \2' \| sha256sum -c -", text)


setup = (ROOT / "CONTRIBUTING.md").read_text()
pins = tool_pins(setup)
if len(pins) != 2 or sorted(pins) != sorted(tool_pins((ROOT / ".github/workflows/build.yml").read_text())):
    raise SystemExit("Keep the contributor downloads and SHA-256 checks in sync with CI")
# The application version and compiler version are independent. Check the
# latter against the installer, documentation and CI, not against the release.
toolchain = re.search(r'toolchain: "([0-9.]+)"', (ROOT / "package.blood").read_text()).group(1)
compiler_url = f"https://github.com/anomalyco/blood/releases/download/v{toolchain}/blood-{toolchain}-linux-x86_64.tar.gz"
compiler_pin = [entry for entry in pins if "/anomalyco/blood/" in entry[0]]
installer = (ROOT / "install").read_text()
if (len(compiler_pin) != 1 or compiler_pin[0][0] != compiler_url or
        f'COMPILER = "{compiler_url}"' not in installer or
        f'COMPILER_SHA256 = "{compiler_pin[0][2]}"' not in installer or
        f"Blood {toolchain}" not in README):
    raise SystemExit("Keep the Blood toolchain pin, installer, documentation and CI aligned")
if "tar --exclude='*.blood' -xzf blood.tar.gz" not in setup:
    raise SystemExit("Keep bundled Blood example sources out of the checkout")
for example in re.findall(r"```bash\n(.*?)\n```", setup, re.S):
    subprocess.run(["bash", "-n"], input=example, text=True, check=True)

links = 0
for name in ("README.md", "docs/TESTING.md", "docs/USAGE.md", "AGENTS.md", *handoff):
    page = ROOT / name
    body = page.read_text()
    targets = re.findall(r'\]\(([^)]+)\)|(?:href|src)="([^"]+)"', body)
    for md, html in targets:
        url = md or html
        if url.startswith("https://"):
            continue
        file, _, section = url.partition("#")
        target = (page.parent / file).resolve() if file else page
        if not target.is_relative_to(ROOT) or not target.is_file():
            raise SystemExit(f"Broken local file link in {name}")
        if section:
            headings = re.findall(r"^#{1,6} (.*)$", target.read_text(), re.M)
            anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
            if section not in anchors:
                raise SystemExit(f"Broken heading link in {name}")
        links += 1

views = ("studio", "doctor", "shortcuts", "commands", "themes", "battery", "displays")
screens = {f"docs/{name}.png": (1020, 680) for name in views}
screens["docs/widgets.png"] = (996, 174)
images = set(screens) | {"docs/blood.webp", "docs/pulse.svg"}


class Gallery(HTMLParser):
    def __init__(self):
        super().__init__()
        self.seen = set()
        self.link = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a":
            self.link = attrs.get("href")
        if tag == "img":
            src = attrs.get("src")
            if src not in images or "srcset" in attrs:
                raise SystemExit("Use only reviewed local images")
            if "alt" not in attrs or (src != "docs/pulse.svg" and not (attrs["alt"] or "").strip()):
                raise SystemExit("Describe each README image")
            if src in screens and self.link != src:
                raise SystemExit("Link each screenshot to the full image")
            self.seen.add(src)

    def handle_endtag(self, tag):
        if tag == "a":
            self.link = None


gallery = Gallery()
gallery.feed(README)
gallery.close()
if gallery.seen != images or re.search(r"!\[[^\]]*\]\(", README):
    raise SystemExit("Use the full local gallery with described img elements")


def check_screen(path, dimensions):
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or struct.unpack_from(">II", data, 16) != dimensions:
        raise SystemExit("Unexpected screenshot format or dimensions")
    pos = 8
    chunks = []
    while pos < len(data):
        n, kind = struct.unpack_from(">I4s", data, pos)
        if kind not in {b"IHDR", b"IDAT", b"pHYs", b"IEND"}:
            raise SystemExit("Unexpected preview metadata")
        chunks.append(kind)
        if zlib.crc32(data[pos + 4:pos + 8 + n]) != struct.unpack_from(">I", data, pos + 8 + n)[0]:
            raise SystemExit("Invalid PNG checksum")
        pos += 12 + n
    if chunks[0] != b"IHDR" or b"IDAT" not in chunks or chunks[-1] != b"IEND":
        raise SystemExit("Incomplete preview")


for screen, dimensions in screens.items():
    check_screen(ROOT / screen, dimensions)

# Simple WebP has one VP8 image chunk and no EXIF, XMP or other metadata.
cover = (ROOT / "docs/blood.webp").read_bytes()
riff, size, kind, payload = struct.unpack_from("<4sI8sI", cover)
if (riff != b"RIFF" or size + 8 != len(cover) or kind != b"WEBPVP8 " or
        20 + payload + payload % 2 != len(cover) or cover[23:26] != b"\x9d\x01\x2a"):
    raise SystemExit("Expected a single WebP banner without metadata")

for node in ElementTree.parse(ROOT / "docs/pulse.svg").iter():
    if node.tag.rsplit("}", 1)[-1] not in {"svg", "defs", "linearGradient", "stop", "path"}:
        raise SystemExit("Use static shapes in the pulse divider")
    for key, value in node.attrib.items():
        if key.startswith("on") or key.endswith("href") or ("url(" in value and value != "url(#trace)"):
            raise SystemExit("Use only local styles in the pulse divider")
print(f"Documentation checks passed ({links} local links, release names and {len(images)} images)")
