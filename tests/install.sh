#!/usr/bin/env bash
set -euo pipefail
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
export HOME="$temp/home"
mkdir -p "$HOME" "$temp/bin"
export PATH="$temp/bin:$PWD/build:/usr/bin:/bin"
cat > "$temp/bin/omarchy-shell" <<'STUB'
#!/usr/bin/env bash
echo "$*" >> "$HOME/calls"
STUB
cat > "$temp/bin/omarchy-plugin-enable" <<'STUB'
#!/usr/bin/env bash
echo "$*" >> "$HOME/calls"
STUB
cat > "$temp/bin/omarchy-plugin-validate" <<'STUB'
#!/usr/bin/env bash
test -f "$1/manifest.json" || exit 1
if grep -q 'klowndev.system' "$1/manifest.json"; then
  test -f "$1/Activity.qml" && test -f "$1/Activity.js"
else
  test -f "$1/Watts.qml" && test -f "$1/Watts.js"
fi
STUB
chmod +x "$temp/bin/"*
./install-widget
target="$HOME/.config/omarchy/plugins/klowndev.watts"
cmp Watts.qml "$target/Watts.qml"
grep -Fxq 'klowndev.watts --section right' "$HOME/calls"
echo 'User edits' >> "$target/Watts.qml"
if ./install-widget 2>/dev/null; then exit 1; fi
grep -Fxq 'User edits' "$target/Watts.qml"
if ./install-widget ../system 2>/dev/null; then exit 1; fi
if ./install-widget system watts 2>/dev/null; then exit 1; fi
./install-widget system
other="$HOME/.config/omarchy/plugins/klowndev.system"
for file in Activity.qml Activity.js manifest.json; do
  cmp "widgets/system/$file" "$other/$file"
done
grep -Fxq 'klowndev.system --section right' "$HOME/calls"
echo 'Keep changes' >> "$other/Activity.qml"
if ./install-widget system 2>/dev/null; then exit 1; fi
grep -Fxq 'Keep changes' "$other/Activity.qml"
grep -Fxq 'User edits' "$target/Watts.qml"
echo 'Both widget installers and overwrite protection passed'
