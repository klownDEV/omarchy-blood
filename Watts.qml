import QtQuick
import Quickshell.Io
import qs.Ui
import qs.Commons as Commons
import "Watts.js" as Watts

BarWidget {
  id: root
  moduleName: "klowndev.watts"

  property var reading: null
  readonly property string label: reading
    ? reading.arrow + Commons.I18n.formatNumber(reading.watts, 1) + " W" : ""
  visible: label.length > 0
  implicitWidth: label.length > 0 ? button.implicitWidth : 0
  implicitHeight: label.length > 0 ? button.implicitHeight : 0

  Process {
    id: query
    command: ["omarchy-blood", "battery", "--json"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.reading = Watts.parse(text)
    }
    onExited: function(code, status) {
      if (code !== 0 || status !== 0) root.reading = null
    }
  }

  Timer {
    interval: 10000
    running: true
    repeat: true
    triggeredOnStart: true
    onTriggered: {
      if (!query.running) query.running = true
    }
  }

  Timer {
    running: query.running
    interval: 3000
    onTriggered: {
      query.running = false
      root.reading = null
    }
  }

  Process {
    id: power
    command: ["omarchy-shell", "-q", "omarchy.power", "toggle"]
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: root.label
    fontSize: Commons.Style.font.caption
    horizontalMargin: 6
    textRotation: root.vertical ? -90 : 0
    fixedHeight: root.vertical ? labelWidth + 12 : -1
    tooltipText: root.reading && root.reading.percentage !== null
      ? Commons.I18n.formatNumber(root.reading.percentage) + "%" : ""
    pressFeedbackButtons: Qt.LeftButton
    onPressed: function(button) {
      if (button === Qt.LeftButton && !power.running) power.running = true
    }
  }
}
