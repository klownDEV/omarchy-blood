#!/usr/bin/env bash
# Run real Omarchy UI components in a temporary offscreen Quickshell.
set -euo pipefail
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
mkdir -p "$d"/{home,run,config,TEST1}
chmod 700 "$d/run"
export OMARCHY_PATH="${OMARCHY_PATH:-/usr/share/omarchy}"
cp -r "$OMARCHY_PATH"/shell/{Ui,Commons} "$d/"
cp Watts.{qml,js} "$d/"
cp widgets/system/Activity.{qml,js} "$d/"
mkdir -p "$d/system/proc" "$d/system/sys/class/thermal/thermal_zone0"
echo "cpu 200 0 0 100" > "$d/system/proc/stat"
printf 'MemTotal: 8388608 kB\nMemAvailable: 6291456 kB\n' > "$d/system/proc/meminfo"
echo "1.50 0.30 0.10 1/300 5000" > "$d/system/proc/loadavg"
echo "cpu-thermal" > "$d/system/sys/class/thermal/thermal_zone0/type"
echo 53500 > "$d/system/sys/class/thermal/thermal_zone0/temp"
echo Battery > "$d/TEST1/type"
echo Discharging > "$d/TEST1/status"
echo 78 > "$d/TEST1/capacity"
echo 13700000 > "$d/TEST1/power_now"
echo sv > "$d/lang"
cat > "$d/shell.qml" <<'QML'
import QtQuick
import Quickshell
ShellRoot {
  Window {
    visible: true
    width: 332
    height: 58
    Rectangle {
      id: strip
      anchors.fill: parent
      color: "#150f16"
      Row {
        anchors.centerIn: parent
        spacing: 10
        Activity { id: stats; anchors.verticalCenter: parent.verticalCenter }
        Rectangle { width: 1; height: 16; color: "#ff5468"; anchors.verticalCenter: parent.verticalCenter }
        Watts { id: widget; anchors.verticalCenter: parent.verticalCenter }
      }
    }
  }
  Timer {
    id: capture
    interval: 100
    onTriggered: {
      if (stats.label !== "CPU 28%  RAM 47%" || widget.label !== "↓16.0 W") return Qt.quit()
      strip.grabToImage(function(image) {
        image.saveToFile(Qt.resolvedUrl("widgets.png"))
        Qt.quit()
      }, Qt.size(strip.width * 3, strip.height * 3))
    }
  }
  Timer {
    running: true
    interval: 1600
    onTriggered: {
      if (Quickshell.env("BLOOD_WIDGET_PREVIEW") === "1") {
        stats.reading = { cpu: 28, ram: 47, heat: 54.8, used: 7.6, control: false }
        widget.reading = { arrow: "↓", percentage: 64, watts: 16 }
        return capture.start()
      }
      if (widget.visible && widget.implicitWidth > 0 && widget.implicitHeight > 0 &&
          widget.label === "↓13,7 W" && widget.reading.percentage === 78)
        console.log("WATTS_PASS", widget.label)
      if (stats.visible && stats.implicitWidth > 0 && stats.implicitHeight > 0 &&
          stats.label === "RAM 25%" && stats.detail === "CPU 53,5 °C  ·  RAM 2,0 GiB") {
        stats.reading = { cpu: 50, ram: 25, heat: null, used: null, control: false }
        if (stats.label === "CPU 50%  RAM 25%") {
          stats.compact = true
          if (stats.label === "CPU 50%") console.log("SYSTEM_PASS")
        }
      }
      Qt.quit()
    }
  }
}
QML
export PATH="$PWD/build:$PATH" HOME="$d/home" XDG_RUNTIME_DIR="$d/run" XDG_CONFIG_HOME="$d/config"
export OMARCHY_LANGUAGE_FILE="$d/lang" OMARCHY_POWER_SUPPLY_PATH="$d"
export OMARCHY_BLOOD_SYSTEM_ROOT="$d/system"
export QT_QPA_PLATFORMTHEME=basic QT_STYLE_OVERRIDE=Fusion QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software
unset WAYLAND_DISPLAY DISPLAY HYPRLAND_INSTANCE_SIGNATURE DBUS_SESSION_BUS_ADDRESS BLOOD_WIDGET_PREVIEW
timeout 8 qs --no-color -p "$d/shell.qml" > "$d/log" 2>&1 || { cat "$d/log"; exit 1; }
grep WATTS_PASS "$d/log" || { cat "$d/log"; exit 1; }
grep SYSTEM_PASS "$d/log" || { cat "$d/log"; exit 1; }
if [[ -n ${STUDIO_PREVIEWS:-} ]]; then
  echo en > "$d/lang"
  BLOOD_WIDGET_PREVIEW=1 QT_SCALE_FACTOR=1 timeout 8 qs --no-color -p "$d/shell.qml" > "$d/log" 2>&1
  install -Dm644 "$d/widgets.png" "$STUDIO_PREVIEWS/en/widgets.png"
fi
