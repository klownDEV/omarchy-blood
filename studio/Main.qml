pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts

ApplicationWindow {
    id: win
    required property var backend
    visible: true
    width: 1020
    height: 680
    minimumWidth: 760
    minimumHeight: 540
    title: "Omarchy Blood Studio"
    color: "#101216"
    Material.theme: Material.Dark
    Material.accent: win.backend.accent
    readonly property color ink: "#f0f2f5"
    readonly property color muted: "#a5adbb"
    readonly property color edge: "#2b3039"
    readonly property bool compact: width < 900 || height < 630
    readonly property bool narrowHeader: width < 950
    readonly property int pad: compact ? 19 : 30
    property int page: 0
    property int selected: 0
    property var catalog: ({})
    property var names: []
    property var battery: ({})
    property var screens: []
    property var ready: [false, false, false, false, false, false, false]
    property var failed: [false, false, false, false, false, false, false]
    property bool paused: false
    readonly property bool onScreen: visible && visibility !== Window.Minimized
    readonly property int reader: !onScreen ? -1 : page === 4 || page === 5 ? page : page === 3 && !paused ? 3 : -1
    readonly property bool watching: reader === 3
    readonly property bool modalOpen: help.visible
    readonly property bool typing: page === 4 && commandView.editing || page === 5 && shortcutView.editing
    property string copied: ""
    readonly property var paletteData: catalog[names[selected]] || null
    readonly property var labels: [qsTr("Themes"), qsTr("Battery"), qsTr("Displays"), qsTr("System"),
                                   qsTr("Commands"), qsTr("Shortcuts"), qsTr("Doctor")]
    readonly property var language: win.backend.language
    readonly property string mono: "monospace"

    function number(value, digits) {
        return typeof value === "number" ? value.toLocaleString(Qt.locale(language), 'f', digits || 0) : "—"
    }
    function titleCase(slug) {
        return (slug || "").split("-").map(word => word.charAt(0).toUpperCase() + word.slice(1)).join(" ")
    }
    function selectStep(delta) {
        if (page === 4) commandView.step(delta)
        if (page === 5) shortcutView.step(delta)
        if (page === 6) doctorView.step(delta)
        if (page === 0 && names.length > 0) {
            selected = (selected + delta + names.length) % names.length
            paletteList.positionViewAtIndex(selected, ListView.Contain)
        }
    }
    function updateFlag(array, index, value) {
        if (array[index] === value) return array
        const a = array.slice()
        a[index] = value
        return a
    }
    function startReader() {
        if (reader === 3) systemView.clear()
        if (reader === 4) commandView.clear(false)
        if (reader === 5) shortcutView.clear(false)
        else shortcutView.clear(true)
        if (reader >= 0) {
            ready = updateFlag(ready, reader, false)
            failed = updateFlag(failed, reader, false)
        }
        win.backend.readPage(reader)
    }
    function primaryAction() {
        if (page === 4 || page === 5) startReader()
        else if (page === 6) {
            ready = updateFlag(ready, 6, false)
            failed = updateFlag(failed, 6, false)
            doctorView.populate({})
            win.backend.refresh(6)
        }
        else if (page !== 3) win.backend.refresh(page)
        else if (failed[3]) startReader()
        else if (ready[3]) paused = !paused
    }
    function reload() {
        if (page !== 3) primaryAction()
        else if (paused) paused = false
        else startReader()
    }
    function copy(value) {
        win.backend.copyColor(value)
        copied = value
        copyTimer.restart()
    }
    function reading(value, unit, decimals) {
        return typeof value === "number" ? number(value, decimals) + " " + unit : "—"
    }
    function powerState(state) {
        switch (state) {
        case "charging": return qsTr("Charging")
        case "discharging": return qsTr("On battery")
        case "holding": return qsTr("Charge limit reached")
        case "fully-charged": return qsTr("Fully charged")
        case "pending-charge": return qsTr("Not charging")
        default: return qsTr("Unknown state")
        }
    }
    Connections {
        target: win.backend
        function onLoaded(index, data, ok) {
            if (index === 0) {
                const prev = win.names[win.selected]
                win.catalog = data
                win.names = Object.keys(data).sort()
                win.selected = Math.max(0, win.names.indexOf(prev || "tokyo-night"))
                paletteList.positionViewAtIndex(win.selected, ListView.Center)
            } else if (index === 1) {
                win.battery = data
            } else if (index === 2) {
                win.screens = data.screens || []
            } else if (index === 3 && win.watching) {
                if (ok) systemView.append(data)
                else systemView.clear()
            } else if (index === 4 && win.reader === 4) {
                if (ok) commandView.populate(data.commands)
                else commandView.clear(false)
            } else if (index === 5 && win.reader === 5) {
                if (ok) shortcutView.populate(data)
                else shortcutView.clear(true)
            } else if (index === 6 && win.page === 6) {
                doctorView.populate(ok ? data : {})
            } else {
                return
            }
            win.ready = win.updateFlag(win.ready, index, true)
            win.failed = win.updateFlag(win.failed, index, !ok)
            // Focus only after the view is visible. A deferred callback could
            // otherwise reclaim focus after Escape or a fast page switch.
            if (ok && index === 4) commandView.focusSearch()
            if (ok && index === 5) shortcutView.focusSearch()
        }
        function onSearchResults(index, indexes) {
            if (win.reader !== index) return
            if (index === 4) commandView.showMatches(indexes)
            if (index === 5) shortcutView.showMatches(indexes)
        }
    }
    Component.onCompleted: {
        // Qt 6.4 has the Material style but no roundedScale property.
        if (typeof win.Material.roundedScale !== "undefined")
            win.Material.roundedScale = Qt.binding(() => win.backend.radius)
        if (Qt.application.arguments.includes("--doctor")) page = 6
        else if (Qt.application.arguments.includes("--shortcuts")) page = 5
        else if (Qt.application.arguments.includes("--commands")) page = 4
        else if (Qt.application.arguments.includes("--system")) page = 3
        else win.backend.refresh(0)
    }
    onPageChanged: {
        copied = ""
        if (page !== 3) {
            paused = false
            systemView.clear()
            if (page < 3) win.backend.refresh(page)
        }
        if (page !== 4) commandView.clear(true)
        if (page === 6) primaryAction()
        else doctorView.populate({})
    }
    onReaderChanged: startReader()
    onSelectedChanged: copied = ""
    Timer { id: copyTimer; interval: 1800; onTriggered: win.copied = "" }
    Timer { running: win.onScreen && win.page === 1; interval: 10000; repeat: true; onTriggered: win.backend.refresh(1) }

    component ViewKey: Shortcut {
        enabled: !win.typing && !help.visible
        context: Qt.ApplicationShortcut
    }
    ViewKey { sequence: "1"; onActivated: win.page = 0 }
    ViewKey { sequence: "2"; onActivated: win.page = 1 }
    ViewKey { sequence: "3"; onActivated: win.page = 2 }
    ViewKey { sequence: "4"; onActivated: win.page = 3 }
    ViewKey { sequence: "5"; onActivated: win.page = 4 }
    ViewKey { sequence: "6"; onActivated: win.page = 5 }
    ViewKey { sequence: "7"; onActivated: win.page = 6 }
    ViewKey { sequences: ["Down", "J"]; onActivated: win.selectStep(1) }
    ViewKey { sequences: ["Up", "K"]; onActivated: win.selectStep(-1) }
    ViewKey { sequence: "Space"; onActivated: win.primaryAction() }
    ViewKey { sequence: "R"; onActivated: win.reload() }
    ViewKey { sequence: "Q"; onActivated: Qt.quit() }
    Shortcut { sequence: "Ctrl+R"; enabled: !help.visible; onActivated: win.reload() }
    Shortcut {
        sequence: "Ctrl+F"; enabled: !help.visible
        onActivated: {
            if (win.page === 5) shortcutView.focusSearch()
            else if (win.page !== 4) win.page = 4
            else commandView.focusSearch()
        }
    }
    Shortcut { sequence: "?"; enabled: !win.typing; onActivated: help.visible ? help.close() : help.open() }
    Shortcut { sequence: "F1"; onActivated: help.visible ? help.close() : help.open() }

    component LabelText: Text {
        color: win.ink
        textFormat: Text.PlainText
        font.pixelSize: 14
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }
    component Caption: LabelText {
        color: win.muted
        font.pixelSize: 12
        font.weight: Font.Medium
    }
    component Action: Rectangle {
        id: action
        property string label
        property bool picked: false
        signal activated()
        implicitHeight: 36
        implicitWidth: actionLabel.implicitWidth + (win.narrowHeader ? 14 : 21)
        Layout.minimumWidth: implicitWidth
        radius: Math.min(5, win.backend.radius)
        color: picked ? "#282d35" : hit.containsMouse ? "#22262e" : "transparent"
        LabelText {
            id: actionLabel
            anchors.centerIn: parent
            text: action.label
            font.pixelSize: win.narrowHeader ? 12 : 14
            font.weight: Font.DemiBold
            color: action.picked ? win.ink : win.muted
        }
        MouseArea {
            id: hit
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: action.activated()
        }
        Accessible.role: Accessible.Button
        Accessible.name: label
        Accessible.onPressAction: activated()
    }
    component ValueRow: RowLayout {
        property string label
        property string value
        Layout.fillWidth: true
        LabelText { text: parent.label; color: win.muted; Layout.fillWidth: true }
        LabelText { text: parent.value; font.family: win.mono; font.pixelSize: 15 }
    }
    component ColorChip: Rectangle {
        id: chip
        required property string hex
        color: hex
        radius: Math.min(4, win.backend.radius)
        border.width: chipHit.containsMouse ? 2 : 1
        border.color: chipHit.containsMouse ? win.ink : "#25ffffff"
        MouseArea {
            id: chipHit
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: win.copy(chip.hex)
        }
        ToolTip.visible: chipHit.containsMouse
        ToolTip.text: chip.hex
        Accessible.role: Accessible.Button
        Accessible.name: qsTr("Copy %1").arg(hex)
        Accessible.onPressAction: win.copy(hex)
    }

    Item {
        anchors.fill: parent
        LayoutMirroring.enabled: Qt.locale(win.language).textDirection === Qt.RightToLeft
        LayoutMirroring.childrenInherit: true
        ColumnLayout {
            anchors.fill: parent
            spacing: 0
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: win.compact ? 59 : 72
                Layout.leftMargin: win.pad
                Layout.rightMargin: win.pad - 8
                spacing: win.narrowHeader ? 3 : 6
                Image { source: "qrc:/studio.svg"; sourceSize.width: 36; sourceSize.height: 36 }
                // Leave room for all controls even with wider fonts or translations.
                Item {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.preferredWidth: brand.implicitWidth
                    LabelText {
                        id: brand
                        anchors.verticalCenter: parent.verticalCenter
                        visible: parent.width >= implicitWidth
                        text: "Blood Studio"
                        font.pixelSize: 19
                        font.weight: Font.Bold
                    }
                }
                Repeater {
                    model: win.labels
                    Action {
                        required property string modelData
                        required property int index
                        objectName: "viewTab" + index
                        label: modelData
                        picked: win.page === index
                        onActivated: win.page = index
                        Rectangle {
                            width: 20; height: 2; anchors.bottom: parent.bottom
                            anchors.horizontalCenter: parent.horizontalCenter
                            visible: parent.picked; color: win.backend.accent
                        }
                    }
                }
                Item { Layout.fillWidth: true }
                Action {
                    objectName: "refreshButton"
                    label: win.failed[win.page] ? qsTr("Retry") : win.page !== 3 ? qsTr("Refresh") :
                           win.paused ? qsTr("Resume") : qsTr("Pause")
                    enabled: win.page < 3 || win.ready[win.page]
                    opacity: enabled ? 1 : 0.5
                    onActivated: win.primaryAction()
                }
                Action { objectName: "helpButton"; label: "?"; onActivated: help.open() }
            }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: win.edge }
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                readonly property bool empty: !win.ready[win.page] || win.failed[win.page] ||
                    (win.page === 0 && !win.paletteData) || (win.page === 1 && !win.battery.state) ||
                    (win.page === 2 && !win.screens.length) || (win.page === 4 && !commandView.rows.length)
                LabelText {
                    visible: parent.empty
                    anchors.centerIn: parent
                    width: parent.width - 80
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    color: win.muted
                    text: !parent.empty ? "" : !win.ready[win.page] ? (win.page === 6 ? qsTr("Checking this desktop…") : qsTr("Loading…")) :
                          win.failed[win.page] ? [qsTr("Check the Blood CLI and the Omarchy themes directory."),
                              qsTr("Cannot read battery data. Check the Blood CLI and Linux power supplies."),
                              qsTr("Cannot read displays. Check Hyprland and hyprctl. Mirroring is unsupported."),
                              qsTr("Cannot read system activity. Check the Blood CLI and access to /proc, then retry."),
                              qsTr("Cannot read commands. Check the Blood CLI and Omarchy installation, then refresh."),
                              qsTr("Cannot read shortcuts. Check hyprctl and your Hyprland session, then retry."),
                              qsTr("Cannot run Blood Doctor. Check the matching Blood CLI and retry.")][win.page] :
                          [qsTr("No palettes found."), qsTr("No system battery detected."), qsTr("No active displays."), "",
                              qsTr("No visible Omarchy commands found.")][win.page]
                }
                RowLayout {
                    anchors.fill: parent
                    visible: win.page === 0 && !parent.empty
                    spacing: 0
                    Rectangle {
                        Layout.fillHeight: true
                        Layout.preferredWidth: win.compact ? 196 : 245
                        color: "#15181d"
                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 12
                            spacing: 8
                            RowLayout {
                                Layout.fillWidth: true
                                Layout.margins: 8
                                Caption { text: qsTr("Stock themes"); font.weight: Font.Bold }
                                Item { Layout.fillWidth: true }
                                Caption { text: win.number(win.names.length); font.family: win.mono }
                            }
                            ListView {
                                id: paletteList
                                Layout.fillHeight: true
                                Layout.fillWidth: true
                                clip: true
                                spacing: 3
                                model: win.names
                                currentIndex: win.selected
                                ScrollBar.vertical: ScrollBar { width: 6 }
                                delegate: Rectangle {
                                    id: item
                                    required property string modelData
                                    required property int index
                                    width: paletteList.width - 5
                                    height: win.compact ? 35 : 40
                                    radius: Math.min(5, win.backend.radius)
                                    color: index === win.selected ? "#2a2f38" : choose.containsMouse ? "#20242b" : "transparent"
                                    Rectangle {
                                        width: 3; height: 19; anchors.verticalCenter: parent.verticalCenter
                                        visible: item.index === win.selected; color: win.backend.accent
                                    }
                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 13
                                        anchors.rightMargin: 10
                                        spacing: 10
                                        Rectangle {
                                            implicitWidth: 12; implicitHeight: 12; radius: 6
                                            color: win.catalog[item.modelData]?.accent || "#888888"
                                        }
                                        LabelText {
                                            Layout.fillWidth: true
                                            text: win.titleCase(item.modelData)
                                            font.pixelSize: 13
                                            color: win.selected === item.index ? win.ink : "#c0c6d1"
                                            font.weight: win.selected === item.index ? Font.Bold : Font.Normal
                                        }
                                    }
                                    MouseArea {
                                        id: choose
                                        hoverEnabled: true
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: win.selected = item.index
                                    }
                                }
                            }
                        }
                    }
                    Rectangle { Layout.fillHeight: true; implicitWidth: 1; color: win.edge }
                    ColumnLayout {
                        id: detail
                        readonly property var t: win.paletteData || ({})
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.margins: win.pad
                        spacing: win.compact ? 11 : 17
                        RowLayout {
                            Layout.fillWidth: true
                            LabelText {
                                text: win.titleCase(win.names[win.selected]); font.pixelSize: win.compact ? 24 : 30
                                font.weight: Font.Bold; Layout.fillWidth: true
                            }
                            Caption { text: detail.t.mode === "light" ? qsTr("Light theme") : qsTr("Dark theme") }
                        }
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            color: detail.t.background || "#171a21"
                            border.color: "#39404e"
                            radius: win.backend.radius
                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: win.compact ? 18 : 26
                                spacing: 6
                                Row {
                                    spacing: 6
                                    Repeater {
                                        model: [1, 3, 2]
                                        Rectangle {
                                            required property int modelData
                                            width: 10; height: 10; radius: 5
                                            color: detail.t.ansi?.[modelData] || "#888888"
                                        }
                                    }
                                }
                                Item { Layout.fillHeight: true }
                                LabelText {
                                    text: "❯  omarchy-blood theme preview"
                                    font.family: win.mono; color: detail.t.accent || win.ink; font.weight: Font.Bold
                                    font.pixelSize: win.compact ? 15 : 18
                                }
                                LabelText {
                                    text: qsTr("The quick brown fox jumps over the lazy dog.")
                                    color: detail.t.foreground || win.ink
                                    font.family: win.mono; font.pixelSize: win.compact ? 14 : 17
                                    Layout.fillWidth: true
                                }
                                Row {
                                    spacing: 0
                                    Layout.topMargin: 6
                                    Repeater {
                                        model: 8
                                        Rectangle {
                                            required property int index
                                            width: win.compact ? 28 : 38; height: 13
                                            color: detail.t.ansi?.[index + 8] || "#888888"
                                        }
                                    }
                                }
                                Item { Layout.fillHeight: true }
                                LabelText {
                                    text: "❯  ▌"; font.family: win.mono; font.pixelSize: 16
                                    color: detail.t.accent || win.ink
                                }
                            }
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            LabelText { text: qsTr("ANSI palette"); font.weight: Font.DemiBold }
                            Item { Layout.fillWidth: true }
                            Caption { text: win.copied ? qsTr("Copied %1").arg(win.copied) : qsTr("Click a swatch to copy its hex value") }
                        }
                        GridLayout {
                            Layout.fillWidth: true; columns: 8; columnSpacing: 5; rowSpacing: 5
                            Repeater {
                                model: detail.t.ansi || []
                                ColorChip {
                                    required property string modelData
                                    hex: modelData
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: win.compact ? 25 : 34
                                }
                            }
                        }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 14
                            Repeater {
                                model: [qsTr("Background"), qsTr("Text"), qsTr("Accent")]
                                ColumnLayout {
                                    id: colorColumn
                                    required property int index
                                    required property string modelData
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    spacing: 5
                                    Caption { text: parent.modelData }
                                    RowLayout {
                                        ColorChip {
                                            id: swatch
                                            hex: [detail.t.background, detail.t.foreground, detail.t.accent][colorColumn.index] || "#000000"
                                            implicitWidth: 18; implicitHeight: 18
                                        }
                                        LabelText { text: swatch.hex; font.family: win.mono; font.pixelSize: 13 }
                                    }
                                }
                            }
                        }
                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: win.edge }
                        RowLayout {
                            Layout.fillWidth: true
                            LabelText { text: qsTr("Text contrast"); color: win.muted }
                            LabelText { text: win.number(detail.t.text_contrast, 2) + ":1"; font.weight: Font.Bold }
                            Item { Layout.fillWidth: true }
                            LabelText {
                                color: detail.t.text_contrast >= 4.5 ? "#83d9b2" : "#f2bc78"
                                text: detail.t.text_contrast >= 4.5 ? qsTr("✓ Meets 4.5:1") : qsTr("Below 4.5:1")
                            }
                        }
                    }
                }
                ColumnLayout {
                    visible: win.page === 1 && !parent.empty
                    anchors.centerIn: parent
                    width: Math.min(600, parent.width - 80)
                    spacing: win.compact ? 14 : 21
                    RowLayout {
                        Layout.fillWidth: true
                        LabelText {
                            text: win.battery.percentage == null ? "—" : win.number(win.battery.percentage) + "%"
                            font.pixelSize: 58; font.weight: Font.Bold; Layout.fillWidth: true
                        }
                        LabelText { text: win.powerState(win.battery.state); color: win.backend.accent; font.pixelSize: 18 }
                    }
                    Rectangle {
                        Layout.fillWidth: true; implicitHeight: 10; color: win.edge; radius: Math.min(5, win.backend.radius)
                        Rectangle {
                            height: parent.height; width: parent.width * (win.battery.percentage || 0) / 100
                            color: win.backend.accent; radius: parent.radius
                        }
                    }
                    ValueRow { label: qsTr("Battery power"); value: win.reading(win.battery.rate_w, "W", 1) }
                    ValueRow { label: qsTr("Stored energy"); value: win.reading(win.battery.energy_wh, "Wh", 1) }
                    ValueRow { label: qsTr("Full capacity"); value: win.reading(win.battery.full_wh, "Wh", 1) }
                    ValueRow { label: qsTr("Estimated time"); value: win.reading(win.battery.minutes, qsTr("min"), 0) }
                    ValueRow { label: qsTr("Charge cycles"); value: win.number(win.battery.cycles) }
                    Caption { text: qsTr("Readings refresh every 10 seconds while this view is open.") }
                }
                ColumnLayout {
                    visible: win.page === 2 && !parent.empty
                    anchors.fill: parent
                    anchors.margins: win.pad
                    spacing: 17
                    LabelText { text: qsTr("Display layout"); font.pixelSize: 27; font.weight: Font.Bold }
                    Rectangle {
                        id: layoutMap
                        Layout.fillWidth: true; Layout.fillHeight: true; color: "#171b22"; radius: win.backend.radius
                        readonly property var boxes: win.screens.map(s => ({
                            x: s.x, y: s.y, name: s.name,
                            w: (s.transform % 2 ? s.height : s.width) / s.scale,
                            h: (s.transform % 2 ? s.width : s.height) / s.scale
                        }))
                        readonly property real leftEdge: boxes.length ? Math.min(...boxes.map(b => b.x)) : 0
                        readonly property real topEdge: boxes.length ? Math.min(...boxes.map(b => b.y)) : 0
                        readonly property real spanX: boxes.length ? Math.max(...boxes.map(b => b.x + b.w)) - leftEdge : 1
                        readonly property real spanY: boxes.length ? Math.max(...boxes.map(b => b.y + b.h)) - topEdge : 1
                        readonly property real factor: Math.max(0, Math.min((width - 72) / spanX, (height - 56) / spanY))
                        Repeater {
                            model: layoutMap.boxes
                            Rectangle {
                                required property var modelData
                                x: (layoutMap.width - layoutMap.spanX * layoutMap.factor) / 2 + (modelData.x - layoutMap.leftEdge) * layoutMap.factor + 3
                                y: (layoutMap.height - layoutMap.spanY * layoutMap.factor) / 2 + (modelData.y - layoutMap.topEdge) * layoutMap.factor + 3
                                width: Math.max(1, modelData.w * layoutMap.factor - 6)
                                height: Math.max(1, modelData.h * layoutMap.factor - 6)
                                border.width: 2; border.color: win.backend.accent; radius: win.backend.radius
                                color: Qt.alpha(win.backend.accent, 0.09)
                                LabelText {
                                    visible: parent.height > 25
                                    anchors.centerIn: parent; width: Math.max(0, parent.width - 10)
                                    horizontalAlignment: Text.AlignHCenter; text: parent.modelData.name
                                    font.weight: Font.Bold; font.pixelSize: 16
                                }
                            }
                        }
                    }
                    ListView {
                        Layout.fillWidth: true; Layout.preferredHeight: Math.min(count * 39, 130)
                        clip: true; model: win.screens
                        delegate: RowLayout {
                            required property var modelData
                            width: ListView.view.width; height: 39
                            LabelText { text: parent.modelData.name; font.weight: Font.Bold; Layout.fillWidth: true }
                            LabelText {
                                text: parent.modelData.width + " × " + parent.modelData.height + "     " +
                                    win.number(parent.modelData.refresh_hz, 1) + " Hz     " + win.number(parent.modelData.scale, 2) + "×"
                                font.family: win.mono
                            }
                        }
                    }
                }
                SystemView {
                    id: systemView
                    host: win
                    objectName: "systemView"
                    anchors.fill: parent
                    anchors.margins: win.pad
                    visible: win.page === 3 && !parent.empty
                }
                CommandView {
                    id: commandView
                    objectName: "commandView"
                    host: win
                    anchors.fill: parent
                    anchors.margins: win.pad
                    visible: win.page === 4 && !parent.empty
                }
                ShortcutView {
                    id: shortcutView
                    objectName: "shortcutView"
                    host: win
                    anchors.fill: parent
                    anchors.margins: win.pad
                    visible: win.page === 5 && !parent.empty
                }
                DoctorView {
                    id: doctorView
                    objectName: "doctorView"
                    host: win
                    anchors.fill: parent
                    anchors.margins: win.pad
                    visible: win.page === 6 && !parent.empty
                }
            }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: win.edge }
            RowLayout {
                Layout.fillWidth: true; Layout.preferredHeight: 34
                Layout.leftMargin: win.pad; Layout.rightMargin: win.pad
                Caption {
                    text: win.page === 4 ? qsTr("Read only · Commands never run here") :
                          win.page === 5 ? qsTr("Read only · Actions stay private") :
                          win.page === 6 ? qsTr("Read only · No automatic repairs") : qsTr("Preview only · Your settings stay unchanged")
                }
                Item { Layout.fillWidth: true }
                Caption {
                    text: win.page === 5 ? qsTr("Ctrl+F  Search   ·   Ctrl+E  Exact   ·   Ctrl+O  Conflicts") :
                          win.page === 6 ? qsTr("↑ ↓  Inspect   ·   Space  Refresh") :
                          win.page === 4 ? (win.typing ? qsTr("↑ ↓  Browse   ·   Esc  Leave search") : qsTr("Ctrl+F  Search   ·   Ctrl+R  Refresh")) :
                          win.page === 0 ? qsTr("↑ ↓  Browse themes") : win.page !== 3 ? qsTr("Space  Refresh") :
                          win.failed[3] ? qsTr("Space  Retry") : win.paused ? qsTr("Space  Resume") : qsTr("Space  Pause")
                }
            }
        }
    }

    Popup {
        id: help
        anchors.centerIn: parent
        width: 490
        height: 488
        modal: true
        focus: true
        padding: 26
        background: Rectangle { color: "#20242b"; border.color: win.edge; radius: win.backend.radius }
        ColumnLayout {
            anchors.fill: parent
            LabelText { text: qsTr("Keyboard shortcuts"); font.pixelSize: 21; font.weight: Font.Bold }
            ValueRow { label: qsTr("Switch view"); value: "1 / 2 / 3 / 4 / 5 / 6 / 7" }
            ValueRow { label: qsTr("Browse items"); value: "↑ ↓ / J K" }
            ValueRow { label: qsTr("Search commands or shortcuts"); value: "Ctrl+F" }
            ValueRow { label: qsTr("Match exact keys"); value: "Ctrl+E" }
            ValueRow { label: qsTr("Show only possible conflicts"); value: "Ctrl+O" }
            ValueRow { label: qsTr("Leave search"); value: "Esc" }
            ValueRow { label: qsTr("Scroll command details"); value: "PgUp / PgDown" }
            ValueRow { label: qsTr("Copy command name or Doctor hint"); value: "Ctrl+Shift+C" }
            ValueRow { label: qsTr("Refresh"); value: "R / Ctrl+R" }
            ValueRow { label: qsTr("Pause or resume system activity"); value: "Space" }
            ValueRow { label: qsTr("Help"); value: "? / F1" }
            ValueRow { label: qsTr("Quit"); value: "Q" }
        }
    }
}
