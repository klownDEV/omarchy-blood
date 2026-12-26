pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var host
    property var rows: []
    property var results: []
    property int total: 0
    property int skipped: 0
    property int overlaps: 0
    property bool onlyOverlaps: false
    property bool exactKeys: false
    property bool waiting: false
    readonly property bool editing: search.editing
    readonly property string query: search.text
    readonly property var matches: onlyOverlaps ? results.filter(i => rows[i].positions.length > 1) : results
    readonly property var group: list.currentIndex >= 0 ? rows[matches[list.currentIndex]] || null : null
    readonly property bool conflict: group !== null && group.positions.length > 1
    readonly property color accent: host.backend.accent.hslLightness < .42
                                    ? Qt.lighter(host.backend.accent, 1.65) : host.backend.accent
    readonly property color caution: "#ffbd78"
    readonly property int inset: host.compact ? 14 : 22
    spacing: host.compact ? 10 : 16

    function clear(reset) {
        results = []
        rows = []
        total = skipped = overlaps = 0
        waiting = false
        if (reset) {
            onlyOverlaps = false
            exactKeys = false
            search.clear()
        }
    }
    function populate(report) {
        total = report.total
        skipped = report.skipped
        overlaps = report.possible_overlaps
        rows = report.groups
        if (search.text.length && rows.length) filter()
        else showMatches(rows.map((_, i) => i))
    }
    function filter() {
        if (!rows.length) return
        waiting = true
        const term = search.text.trim()
        host.backend.filter(5, exactKeys && term && !term.startsWith("=") ? "=" + term : term)
    }
    function showMatches(indexes) {
        results = indexes
        waiting = false
    }
    function focusSearch() { search.focusSearch() }
    function step(delta) {
        if (!matches.length) return
        list.currentIndex = Math.max(0, Math.min(matches.length - 1, list.currentIndex + delta))
        list.positionViewAtIndex(list.currentIndex, ListView.Contain)
    }
    function eventLabel(event) {
        switch (event) {
        case "release": return qsTr("Release")
        case "long_press": return qsTr("Long press")
        case "click": return qsTr("Click")
        case "drag": return qsTr("Drag")
        default: return qsTr("Press")
        }
    }
    function contextLabel(context) {
        return context ? qsTr("Map %1").arg(host.number(context)) : qsTr("Default")
    }
    onMatchesChanged: {
        list.currentIndex = matches.length ? 0 : -1
        list.positionViewAtBeginning()
    }
    onExactKeysChanged: filter()
    Shortcut {
        sequence: "Ctrl+E"
        enabled: view.visible && !view.host.modalOpen
        context: Qt.ApplicationShortcut
        onActivated: view.exactKeys = !view.exactKeys
    }
    Shortcut {
        sequence: "Ctrl+O"
        enabled: view.visible && !view.host.modalOpen
        context: Qt.ApplicationShortcut
        onActivated: view.onlyOverlaps = !view.onlyOverlaps
    }

    component LabelLine: Text {
        color: view.host.ink
        textFormat: Text.PlainText
        font.pixelSize: 14
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }
    component Caption: LabelLine {
        color: view.host.muted
        font.pixelSize: 12
    }
    component Entry: RowLayout {
        required property string label
        required property string value
        Layout.fillWidth: true
        LabelLine { text: parent.label; color: view.host.muted; Layout.fillWidth: true }
        LabelLine { text: parent.value; font.weight: Font.DemiBold }
    }
    component Toggle: Rectangle {
        id: toggle
        required property string label
        required property string hint
        required property bool checked
        required property color tint
        signal activated()
        Layout.preferredWidth: filterText.implicitWidth + (view.host.compact ? 20 : 28)
        Layout.preferredHeight: search.implicitHeight
        radius: view.host.backend.radius
        border.color: checked ? tint : view.host.edge
        color: checked ? Qt.alpha(tint, .11) : filterHit.containsMouse ? "#262b34" : "#181c23"
        LabelLine {
            id: filterText
            anchors.centerIn: parent
            text: toggle.label
            font.weight: Font.DemiBold
            font.pixelSize: view.host.compact ? 13 : 14
            color: toggle.checked ? toggle.tint : view.host.muted
        }
        MouseArea {
            id: filterHit
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: toggle.activated()
        }
        ToolTip.visible: filterHit.containsMouse
        ToolTip.text: hint
        ToolTip.delay: 600
        Accessible.role: Accessible.CheckBox
        Accessible.checked: checked
        Accessible.name: label
        Accessible.onPressAction: activated()
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 16
        LabelLine {
            text: qsTr("Shortcut Inspector")
            font.pixelSize: view.host.compact ? 22 : 27
            font.weight: Font.Bold
        }
        Item { Layout.fillWidth: true }
        LabelLine {
            text: qsTr("Bindings  %1").arg(view.host.number(view.total))
            color: view.host.muted
        }
        LabelLine {
            text: qsTr("Skipped  %1").arg(view.host.number(view.skipped))
            color: view.skipped > 0 ? view.caution : view.host.muted
        }
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: 10
        SearchBar {
            id: search
            owner: view
            fieldName: "shortcutSearch"
            name: qsTr("Search shortcuts")
            prompt: qsTr("Search keys, e.g. Super + Shift + S")
        }
        Toggle {
            objectName: "exactFilter"
            label: qsTr("Exact keys")
            hint: qsTr("Match the full combination · Ctrl+E")
            checked: view.exactKeys
            tint: view.accent
            onActivated: view.exactKeys = !view.exactKeys
        }
        Toggle {
            objectName: "overlapFilter"
            label: qsTr("Possible conflicts  %1").arg(view.host.number(view.overlaps))
            hint: qsTr("Toggle conflicts only · Ctrl+O")
            checked: view.onlyOverlaps
            tint: view.caution
            onActivated: view.onlyOverlaps = !view.onlyOverlaps
        }
    }
    Item {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Column {
            anchors.centerIn: parent
            width: parent.width - 30
            spacing: 10
            visible: !view.matches.length && !view.waiting
            LabelLine {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                font.weight: Font.DemiBold
                font.pixelSize: 18
                text: !view.total ? qsTr("No bindings reported") :
                      !view.rows.length ? qsTr("No supported bindings") :
                      view.onlyOverlaps && !view.overlaps ? qsTr("No exact conflicts found") :
                      qsTr("No matching shortcuts")
            }
            LabelLine {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                color: view.host.muted
                text: !view.total ? qsTr("Refresh after adding a binding in Hyprland.") :
                      !view.rows.length ? qsTr("All records were skipped. Check your Hyprland version.") :
                      view.onlyOverlaps ? qsTr("Turn off the conflict filter to see other bindings.") :
                      view.exactKeys ? qsTr("Check every modifier. Skipped bindings cannot be searched.") :
                      qsTr("Try a single key. Skipped bindings cannot be searched.")
            }
        }
        RowLayout {
            anchors.fill: parent
            visible: view.matches.length > 0
            spacing: view.inset
            ListView {
                id: list
                objectName: "shortcutList"
                Layout.fillWidth: true
                Layout.preferredWidth: 3
                Layout.fillHeight: true
                clip: true
                model: view.matches
                spacing: 3
                ScrollBar.vertical: ScrollBar {}
                delegate: Rectangle {
                    id: row
                    required property int modelData
                    required property int index
                    readonly property var record: view.rows[modelData] || null
                    readonly property bool repeated: record !== null && record.positions.length > 1
                    width: ListView.view.width - 6
                    height: view.host.compact ? 51 : 60
                    color: ListView.isCurrentItem ? "#262c36" : hit.containsMouse ? "#1b2028" : "transparent"
                    radius: Math.min(5, view.host.backend.radius)
                    Rectangle {
                        width: 3; height: parent.height - 16
                        anchors.verticalCenter: parent.verticalCenter
                        color: view.accent; visible: row.ListView.isCurrentItem
                    }
                    Column {
                        anchors.left: parent.left
                        anchors.leftMargin: 14
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 72
                        spacing: 4
                        LabelLine {
                            width: parent.width
                            text: row.record ? row.record.chord : ""
                            font.family: view.host.mono
                            font.weight: Font.Bold
                            color: row.ListView.isCurrentItem ? view.accent : view.host.ink
                        }
                        Caption {
                            text: row.record ? view.eventLabel(row.record.event) + "  ·  " +
                                              view.contextLabel(row.record.context) : ""
                        }
                    }
                    LabelLine {
                        anchors.right: parent.right
                        anchors.rightMargin: 16
                        anchors.verticalCenter: parent.verticalCenter
                        color: view.caution
                        font.weight: Font.DemiBold
                        visible: row.repeated
                        text: row.record ? "×" + view.host.number(row.record.positions.length) : ""
                    }
                    MouseArea {
                        id: hit
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: { list.currentIndex = row.index; view.forceActiveFocus() }
                    }
                    Accessible.role: Accessible.ListItem
                    Accessible.name: row.record ? row.record.chord + " " + view.eventLabel(row.record.event) : ""
                    Accessible.onPressAction: list.currentIndex = row.index
                }
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredWidth: 4
                Layout.fillHeight: true
                color: "#171b21"
                border.color: view.host.edge
                radius: view.host.backend.radius
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: view.inset
                    spacing: view.host.compact ? 10 : 15
                    RowLayout {
                        spacing: 8
                        Rectangle {
                            width: 8; height: 8; radius: 4
                            color: view.conflict ? view.caution : "#7bdcb1"
                        }
                        LabelLine {
                            color: view.conflict ? view.caution : "#7bdcb1"
                            font.weight: Font.DemiBold
                            text: view.conflict ? qsTr("Possible conflict") : qsTr("Single binding")
                        }
                    }
                    LabelLine {
                        objectName: "shortcutTitle"
                        Layout.fillWidth: true
                        text: view.group ? view.group.chord : ""
                        color: view.accent
                        font.family: view.host.mono
                        font.pixelSize: view.host.compact ? 17 : 21
                        font.weight: Font.Bold
                        wrapMode: Text.WrapAnywhere
                        maximumLineCount: 3
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: view.host.edge }
                    Entry { label: qsTr("Trigger"); value: view.group ? view.eventLabel(view.group.event) : "" }
                    Entry { label: qsTr("Submap"); value: view.group ? view.contextLabel(view.group.context) : "" }
                    Entry {
                        label: qsTr("Record numbers")
                        value: {
                            if (!view.group) return ""
                            const ids = view.group.positions
                            return ids.slice(0, 4).map(n => "#" + view.host.number(n)).join(", ") +
                                   (ids.length > 4 ? "  +" + view.host.number(ids.length - 4) : "")
                        }
                    }
                    Item { Layout.fillHeight: true }
                    LabelLine {
                        Layout.fillWidth: true
                        text: view.conflict ?
                            qsTr("These bindings share the same keys, trigger and submap. Multiple actions can be intentional.") :
                            qsTr("One binding matches this key combination, trigger and submap.")
                        wrapMode: Text.WordWrap
                        font.pixelSize: view.host.compact ? 13 : 14
                        color: view.host.muted
                        lineHeight: 1.2
                    }
                }
            }
        }
    }
}
