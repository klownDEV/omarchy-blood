#!/usr/bin/env bash
# Exercise real keyboard navigation with isolated, invented data.
set -euo pipefail
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
export HOME="$d/home" XDG_RUNTIME_DIR="$d/run" XDG_CONFIG_HOME="$d/config" XDG_CACHE_HOME="$d/cache"
export XDG_STATE_HOME="$d/state" XDG_DATA_HOME="$d/data" XDG_CONFIG_DIRS="$d/etc"
export OMARCHY_PATH="${OMARCHY_PATH:-/usr/share/omarchy}" OMARCHY_POWER_SUPPLY_PATH="$d/power"
export OMARCHY_BLOOD_SYSTEM_ROOT="$d/system"
export QT_QPA_PLATFORMTHEME=basic QT_STYLE_OVERRIDE=Fusion QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software
export QT_FORCE_STDERR_LOGGING=1 QML_DISABLE_DISK_CACHE=1
unset WAYLAND_DISPLAY DISPLAY HYPRLAND_INSTANCE_SIGNATURE DBUS_SESSION_BUS_ADDRESS OMARCHY_LANGUAGE_FILE
mkdir -p "$d"/{home,run,config/omarchy,power/TEST0,bin}
mkdir -p "$d/system/proc" "$d/system/sys/class/hwmon/hwmon0"
echo "cpu 100 0 40 400 20 2 3 0 10 5" > "$d/system/proc/stat"
printf 'MemTotal: 16777216 kB\nMemAvailable: 10485760 kB\nSwapTotal: 4194304 kB\nSwapFree: 3670016 kB\n' > "$d/system/proc/meminfo"
echo '1.23 0.88 0.70 2/300 444' > "$d/system/proc/loadavg"
echo coretemp > "$d/system/sys/class/hwmon/hwmon0/name"
echo 'Package id 0' > "$d/system/sys/class/hwmon/hwmon0/temp1_label"
echo 54750 > "$d/system/sys/class/hwmon/hwmon0/temp1_input"
chmod 700 "$d/run"
cp build/omarchy-blood build/studio-test/studio-test "$d/bin/"
# Keep saved previews independent of the installed desktop and its themes.
if [[ -n ${STUDIO_PREVIEWS:-} ]]; then
  export STUDIO_FIXTURES=1 QT_SCALE_FACTOR=1
  mkdir -p "$HOME/.local/state/omarchy/current/theme"
  cp docs/blood-moon/colors.toml "$HOME/.local/state/omarchy/current/theme/"
fi
# CI has no installed desktop. Use invented palettes for the UI tests.
# The desktop regression suite checks every stock palette separately.
if [[ -n ${STUDIO_FIXTURES:-} || ! -d "$OMARCHY_PATH/themes" ]]; then
  export OMARCHY_PATH="$d/desktop"
  mkdir -p "$OMARCHY_PATH/themes/blood-moon"
  cp docs/blood-moon/colors.toml "$OMARCHY_PATH/themes/blood-moon/"
  for palette in dusk dawn; do
    mkdir -p "$OMARCHY_PATH/themes/$palette"
    cat > "$OMARCHY_PATH/themes/$palette/colors.toml" <<'PALETTE'
bg = "#151820"
fg = "#fafafa"
color1 = "#ff7066"
color2 = "#78c092"
color3 = "#ffcd77"
color4 = "#6b9bfe"
purple = "#cc88fa"
cyan = "#52dede"
accent = "#ffa36c"
PALETTE
  done
  sed -i 's/#151820/#fafafa/;s/fg = "#fafafa"/fg = "#151820"/;s/#ffa36c/#543026/' \
    "$OMARCHY_PATH/themes/dawn/colors.toml"
fi
"$PWD/build/omarchy-blood-studio" --check-runtime
echo Battery > "$d/power/TEST0/type"
echo Discharging > "$d/power/TEST0/status"
echo 64 > "$d/power/TEST0/capacity"
echo 16000000 > "$d/power/TEST0/power_now"
echo 32000000 > "$d/power/TEST0/energy_now"
echo 50000000 > "$d/power/TEST0/energy_full"
echo 40 > "$d/power/TEST0/cycle_count"
cat > "$d/bin/hyprctl" <<'STUB'
#!/bin/sh
if [ "$*" = "-j configerrors" ]; then
  case "$BLOOD_STUDIO_CASE" in
    offline) echo PRIVATE_ERROR >&2; exit 1 ;;
    config) echo '["PRIVATE_CONFIG", "PRIVATE_PATH"]' ;;
    *) echo '[]' ;;
  esac
  exit 0
fi
if [ "$*" = binds ]; then
  case "$BLOOD_STUDIO_CASE" in
    offline) echo PRIVATE_ERROR >&2; exit 1 ;;
    empty) exit 0 ;;
  esac
  key() {
    printf 'bind\n\tflags: %s\n\tmodmask: %s\n\tsubmap: %s\n\tkey: %s\n\tkeycode: 0\n' "$3" "$1" "$4" "$2"
    printf '\tdescription: PRIVATE_DESCRIPTION\n\tdispatcher: PRIVATE_ACTION\n\targ: PRIVATE_ARGUMENT\n\n'
  }
  key 65 S
  key 65 S repeat
  key 65 S release
  key 64 Return
  key 64 Space
  key 12 T
  key 12 T locked
  key 65 M
  key 65 M "" PRIVATE_SUBMAP
  key 64 D
  key 64 Q
  key 65 R
  key 64 mouse:272 click
  key 2 C
  key 5 F12
  key 8 Tab
  exit 0
fi
[ "$*" = "monitors -j" ] || exit 1
echo '[{"name":"DP-3","width":2560,"height":1440,"refreshRate":144,"x":0,"y":0,"scale":1,"transform":0},{"name":"HDMI-A-1","width":1920,"height":1080,"refreshRate":60,"x":2560,"y":-240,"scale":1,"transform":1}]'
STUB
cat > "$d/bin/pacman" <<'STUB'
#!/bin/sh
[ "$*" = "--database --check --quiet" ] || exit 3
echo PRIVATE_PACKAGE
exit 0
STUB
cat > "$d/bin/df" <<'STUB'
#!/bin/sh
[ "$*" = "--output=avail --block-size=1 /" ] || exit 3
echo Available
if [ "$BLOOD_STUDIO_CASE" = healthy ]; then echo 21474836480; else echo 6979321856; fi
STUB
cat > "$d/bin/systemctl" <<'STUB'
#!/bin/sh
[ "$1" = --system ] && exit 0
[ "$1" = --user ] || exit 3
[ "$BLOOD_STUDIO_CASE" = healthy ] && exit 0
echo 'PRIVATE_FIRST.service loaded failed failed PRIVATE_DESCRIPTION'
echo 'PRIVATE_SECOND.service loaded failed failed PRIVATE_DESCRIPTION'
STUB
printf '#!/bin/sh\necho unexpected > "$HOME/invoked"\n' > "$d/bin/omarchy"
chmod 700 "$d/bin"/{hyprctl,systemctl,df,pacman,omarchy}
unset BLOOD_STUDIO_CASE
# The command browser must only read these headers, even when copying a
# name. Its dedicated run needs neither an Omarchy session nor a real shell.
mkdir -p "$d/stock/bin"
command_fixture() {
  local name=$1
  shift
  {
    printf '#!/bin/sh\n'
    printf '# omarchy:%s\n' "$@"
    printf 'echo unexpected > "$HOME/invoked"\n'
  } > "$d/stock/bin/omarchy-$name"
  chmod 700 "$d/stock/bin/omarchy-$name"
}
command_fixture capture-screenshot 'summary=Take a screenshot of a region, window or the full screen' \
  'args=[smart|region|windows|fullscreen|scroll] [copy|save]' \
  'examples=omarchy screenshot | omarchy capture screenshot region' 'alias=omarchy screenshot'
command_fixture capture-qr 'summary=Decode a QR code from a screenshot region'
command_fixture capture-text 'summary=Copy text from a screenshot'
command_fixture capture-screenrecording 'summary=Record a screen or window' \
  'args=[--fullscreen] [--with-desktop-audio] [--with-microphone-audio] [--with-webcam] [--resolution=<size>] [--stop-recording]'
command_fixture brightness-display 'summary=Adjust the display brightness'
command_fixture brightness-keyboard 'summary=Adjust the keyboard brightness'
command_fixture battery-status 'summary=Show battery power'
command_fixture audio-output-volume 'summary=Change the output volume'
command_fixture theme-bg-switcher 'summary=Open the background switcher' 'alias=omarchy background'
command_fixture restart-wifi 'summary=Restart Wi-Fi' 'requires-sudo=true'
command_fixture helper 'summary=Hidden helper' 'hidden=true'
export PATH="$d/bin:/usr/bin:/bin"
for lang in en sv; do
  echo "$lang" > "$d/config/omarchy/language"
  mkdir -p "$d/$lang"
  cd "$d/$lang"
  timeout 20 "$d/bin/studio-test" >output.log 2>&1 || { cat output.log; exit 1; }
  timeout 8 "$d/bin/studio-test" --system >>output.log 2>&1 || { cat output.log; exit 1; }
  OMARCHY_PATH="$d/stock" timeout 20 "$d/bin/studio-test" --commands >>output.log 2>&1 || { cat output.log; exit 1; }
  timeout 20 "$d/bin/studio-test" --shortcuts >>output.log 2>&1 || { cat output.log; exit 1; }
  timeout 20 "$d/bin/studio-test" --doctor >>output.log 2>&1 || { cat output.log; exit 1; }
  test ! -e "$HOME/invoked"
  if grep -E 'qrc:/|TypeError|ReferenceError|QML .*error|Destroyed while process|Ambiguous shortcut|PRIVATE_' output.log; then exit 1; fi
  if [[ -n ${STUDIO_PREVIEWS:-} ]]; then
    mkdir -p "$STUDIO_PREVIEWS/$lang"
    cp ./*.png "$STUDIO_PREVIEWS/$lang/"
  fi
  echo "Studio offscreen navigation passed ($lang)"
done
