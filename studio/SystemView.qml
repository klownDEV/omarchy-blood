pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var host
    property var samples: []
    property int cursorAge: 0
    property int hoverAge: -1
    readonly property int age: hoverAge >= 0 ? hoverAge : cursorAge
    readonly property var sample: samples[samples.length - 1 - age] || ({})
    readonly property int span: Math.min(60, Math.max(10, Math.ceil((samples.length - 1) / 10) * 10))
    readonly property color cpuColor: view.host.backend.accent.hslLightness < 0.42 ? Qt.lighter(view.host.backend.accent, 1.65) : view.host.backend.accent
    readonly property color ramColor: cpuColor.hslHue > 0.4 && cpuColor.hslHue < 0.65 ? "#f5a589" : "#76dace"
    spacing: host.compact ? 11 : 18

    function clear() {
        samples = []
        cursorAge = 0
        hoverAge = -1
    }
    function append(data) {
        // A maximum of 61 samples spans 60 one-second intervals.
        samples = samples.slice(-60).concat([data])
    }
    function step(offset) {
        hoverAge = -1
        cursorAge = Math.max(0, Math.min(samples.length - 1, cursorAge + offset))
    }
    function gib(used, total) {
        if (typeof used !== "number" || typeof total !== "number") return "—"
        return host.number(used / 1048576, 1) + " / " + host.number(total / 1048576, 1) + " GiB"
    }
    function percent(value) {
        return typeof value === "number" ? host.number(value, 1) + "%" : "—"
    }
    Shortcut {
        sequence: "Left"; context: Qt.ApplicationShortcut; enabled: view.visible && view.host.paused
        onActivated: view.step(1)
    }
    Shortcut {
        sequence: "Right"; context: Qt.ApplicationShortcut; enabled: view.visible && view.host.paused
        onActivated: view.step(-1)
    }

    component Type: Text {
        color: view.host.ink
        textFormat: Text.PlainText
        font.pixelSize: 14
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }
    component Small: Type {
        font.pixelSize: 13
        color: view.host.muted
    }
    component Divider: Rectangle { implicitWidth: 1; Layout.fillHeight: true; color: view.host.edge }
    component Metric: RowLayout {
        required property string title
        required property color marker
        required property string reading
        spacing: 10
        Rectangle { implicitWidth: 10; implicitHeight: 10; radius: 5; color: parent.marker }
        Type { text: parent.title; font.weight: Font.DemiBold }
        Type { text: parent.reading; font.pixelSize: view.host.compact ? 26 : 34; font.weight: Font.Bold }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 9
        Type {
            text: qsTr("System activity")
            font.pixelSize: view.host.compact ? 24 : 28
            font.weight: Font.Bold
            Layout.fillWidth: true
        }
        Small {
            text: view.age > 0 ? qsTr("%1 s ago").arg(view.host.number(view.age)) :
                  view.host.paused ? qsTr("← →  Inspect samples") : qsTr("Updates every second")
        }
        Rectangle {
            implicitWidth: 8; implicitHeight: 8; radius: 4; Layout.leftMargin: 8
            color: view.host.paused ? "#f2bc78" : "#83d9b2"
        }
        Type { text: view.host.paused ? qsTr("Paused") : qsTr("Live"); font.weight: Font.DemiBold }
    }
    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: false
        spacing: view.host.compact ? 18 : 28
        Metric { title: "CPU"; marker: view.cpuColor; reading: view.percent(view.sample.cpu_percent) }
        Divider { Layout.topMargin: 6; Layout.bottomMargin: 6 }
        Metric { title: qsTr("Memory"); marker: view.ramColor; reading: view.percent(view.sample.memory_percent) }
        Item { Layout.fillWidth: true }
        Type {
            text: view.gib(view.sample.memory_used_kib, view.sample.memory_total_kib)
            font.family: view.host.mono; color: view.host.muted
        }
    }
    Rectangle {
        Layout.fillHeight: true
        Layout.minimumHeight: 170
        Layout.preferredHeight: 300
        Layout.fillWidth: true
        radius: view.host.backend.radius
        color: "#161a21"
        border.color: view.host.edge
        Item {
            id: plot
            objectName: "historyPlot"
            anchors.fill: parent
            anchors.leftMargin: 62
            anchors.rightMargin: 22
            anchors.topMargin: 21
            anchors.bottomMargin: 38
            Repeater {
                model: 5
                Item {
                    required property int index
                    y: Math.round(index * plot.height / 4)
                    width: plot.width
                    Rectangle { width: parent.width; height: 1; color: "#303641" }
                    Small {
                        anchors.right: parent.left; anchors.rightMargin: 12; y: -height / 2
                        font.pixelSize: 11; font.family: view.host.mono
                        text: view.host.number(100 - parent.index * 25) + "%"
                    }
                }
            }
            Repeater {
                model: 5
                Small {
                    required property int index
                    x: (plot.width - width) * index / 4
                    y: plot.height + 11
                    font.pixelSize: 11; font.family: view.host.mono
                    text: index === 4 ? (view.host.paused ? qsTr("Latest") : qsTr("Now")) :
                          "−" + view.host.number(view.span * (4 - index) / 4, view.span % 20 && index % 2 ? 1 : 0) + " s"
                }
            }
            Canvas {
                id: trend
                anchors.fill: parent
                anchors.margins: -6
                readonly property var points: view.samples
                readonly property int highlight: view.age
                readonly property color primary: view.cpuColor
                onPointsChanged: requestPaint()
                onHighlightChanged: requestPaint()
                onPrimaryChanged: requestPaint()
                onVisibleChanged: if (visible) requestPaint()
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onPaint: {
                    const ctx = getContext("2d")
                    ctx.reset()
                    if (!points.length || plot.width < 1 || plot.height < 1) return
                    const px = i => 6 + plot.width * (1 - (points.length - 1 - i) / view.span)
                    const py = n => 6 + plot.height * (1 - n / 100)
                    const current = points.length - 1 - highlight
                    ctx.lineJoin = "round"
                    ctx.lineCap = "round"
                    function trace(key, color, fill) {
                        let start = -1
                        for (let i = 0; i <= points.length; ++i) {
                            const v = i < points.length ? points[i][key] : null
                            if (typeof v === "number") {
                                if (start < 0) {
                                    start = i
                                    ctx.beginPath()
                                    ctx.moveTo(px(i), py(v))
                                } else {
                                    ctx.lineTo(px(i), py(v))
                                }
                            } else if (start >= 0) {
                                ctx.strokeStyle = color
                                ctx.lineWidth = 2.5
                                ctx.stroke()
                                if (fill) {
                                    ctx.lineTo(px(i - 1), py(0))
                                    ctx.lineTo(px(start), py(0))
                                    ctx.closePath()
                                    const shade = ctx.createLinearGradient(0, 0, 0, height)
                                    shade.addColorStop(0, Qt.alpha(color, 0.31))
                                    shade.addColorStop(1, Qt.alpha(color, 0.025))
                                    ctx.fillStyle = shade
                                    ctx.fill()
                                }
                                start = -1
                            }
                        }
                    }
                    function marker(key, color) {
                        const n = points[current]?.[key]
                        if (typeof n !== "number") return
                        ctx.beginPath()
                        ctx.arc(px(current), py(n), 4, 0, 2 * Math.PI)
                        ctx.fillStyle = color
                        ctx.fill()
                        ctx.lineWidth = 1.5
                        ctx.strokeStyle = "#161a21"
                        ctx.stroke()
                    }
                    trace("cpu_percent", primary, true)
                    trace("memory_percent", view.ramColor, false)
                    if (highlight > 0) {
                        ctx.strokeStyle = "#7c8698"
                        ctx.lineWidth = 1
                        ctx.beginPath()
                        ctx.moveTo(px(current), py(0))
                        ctx.lineTo(px(current), py(100))
                        ctx.stroke()
                    }
                    marker("cpu_percent", primary)
                    marker("memory_percent", view.ramColor)
                }
            }
            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.CrossCursor
                onPositionChanged: mouse => {
                    const n = Math.round((1 - mouse.x / width) * view.span)
                    view.hoverAge = n >= view.samples.length ? -1 : n
                }
                onExited: view.hoverAge = -1
            }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: false
        Layout.topMargin: 2
        spacing: view.host.compact ? 20 : 32
        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 230
            spacing: 7
            Small { text: view.sample.temperature_control ? qsTr("CPU control (Tctl)") : qsTr("CPU temperature") }
            Type {
                text: view.sample.temperature_c == null ? qsTr("No sensor") :
                      view.host.reading(view.sample.temperature_c, "°C", 1)
                font.pixelSize: view.host.compact ? 19 : 23; font.weight: Font.DemiBold
            }
        }
        Divider {}
        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 280
            spacing: 7
            Small { text: qsTr("Swap usage") }
            Type {
                text: view.sample.swap_total_kib === 0 ? qsTr("No swap") :
                      view.gib(view.sample.swap_used_kib, view.sample.swap_total_kib)
                font.pixelSize: view.host.compact ? 19 : 23; font.weight: Font.DemiBold
            }
        }
        Divider {}
        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 355
            spacing: 7
            Small { text: qsTr("Load average · 1 / 5 / 15 min") }
            Type {
                text: [view.sample.load_1, view.sample.load_5, view.sample.load_15].map(n => view.host.number(n, 2)).join("   ")
                font.family: view.host.mono; font.pixelSize: view.host.compact ? 17 : 21
                Layout.fillWidth: true
            }
        }
    }
}
