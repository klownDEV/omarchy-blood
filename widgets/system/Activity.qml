import QtQuick
import Quickshell.Io
import qs.Ui
import qs.Commons as Commons
import "Activity.js" as ActivityData

BarWidget {
  id: root
  moduleName: "klowndev.system"
  property var reading: null
  property bool compact: false
  readonly property string cpu: reading && reading.cpu !== null
    ? "CPU " + Commons.I18n.formatNumber(reading.cpu, 0) + "%" : ""
  readonly property string ram: reading
    ? "RAM " + Commons.I18n.formatNumber(reading.ram, 0) + "%" : ""
  readonly property string label: !cpu ? ram : compact ? cpu : cpu + "  " + ram
  readonly property string detail: {
    if (!reading) return ""
    const parts = []
    if (reading.heat !== null)
      parts.push((reading.control ? "Tctl " : "CPU ") + Commons.I18n.formatNumber(reading.heat, 1) + " °C")
    if (reading.used !== null)
      parts.push("RAM " + Commons.I18n.formatNumber(reading.used, 1) + " GiB")
    else if (compact) parts.push(ram)
    return parts.join("  ·  ")
  }
  visible: label.length > 0
  implicitWidth: label.length > 0 ? button.implicitWidth : 0
  implicitHeight: label.length > 0 ? button.implicitHeight : 0

  Process {
    id: query
    command: ["omarchy-blood", "system", "--watch"]
    stdout: SplitParser {
      onRead: function(line) {
        root.reading = ActivityData.parse(line)
        if (root.reading) stale.restart()
      }
    }
    onExited: {
      stale.stop()
      root.reading = null
    }
  }

  // Keep a single sampler open. After a lost or hung reader, wait for
  // the next retry instead of spawning a tight loop in the shell.
  Timer {
    running: true
    interval: 15000
    repeat: true
    triggeredOnStart: true
    onTriggered: {
      if (!query.running) {
        query.running = true
        stale.restart()
      }
    }
  }
  Timer {
    id: stale
    interval: 5000
    onTriggered: {
      root.reading = null
      query.running = false
    }
  }

  WidgetButton {
    id: button
    bar: root.bar
    text: root.label
    fontSize: Commons.Style.font.caption
    horizontalMargin: 6
    textRotation: root.vertical ? -90 : 0
    fixedHeight: root.vertical ? labelWidth + 12 : -1
    tooltipText: root.detail
    pressFeedbackButtons: Qt.LeftButton
    onPressed: function(button) {
      if (button === Qt.LeftButton) root.compact = !root.compact
    }
  }
}
