pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var host
    property var rows: []
    property var matches: []
    property bool waiting: false
    property string copyFeedback: ""
    readonly property bool editing: search.editing
    readonly property var command: list.currentIndex >= 0 && list.currentIndex < matches.length
                                   ? rows[matches[list.currentIndex]] || null : null
    readonly property color accent: host.backend.accent.hslLightness < .42
                                    ? Qt.lighter(host.backend.accent, 1.65) : host.backend.accent
    readonly property int inset: host.compact ? 14 : 22
    spacing: host.compact ? 14 : 20

    function clear(resetQuery) {
        matches = []
        rows = []
        waiting = false
        copyFeedback = ""
        if (resetQuery) search.clear()
    }
    function populate(commands) {
        rows = commands
        if (search.text.length) filter()
        else showMatches(rows.map((_, i) => i))
    }
    function filter() {
        if (!rows.length) return
        waiting = true
        host.backend.filter(4, search.text)
    }
    function showMatches(indexes) {
        matches = indexes
        list.currentIndex = indexes.length ? 0 : -1
        list.positionViewAtBeginning()
        waiting = false
    }
    function focusSearch() {
        search.focusSearch()
    }
    function step(delta) {
        if (!matches.length) return
        list.currentIndex = Math.max(0, Math.min(matches.length - 1, list.currentIndex + delta))
        list.positionViewAtIndex(list.currentIndex, ListView.Contain)
    }
    function scrollDetails(direction) {
        const end = Math.max(0, details.contentHeight - details.height)
        details.cancelFlick()
        details.contentY = Math.max(0, Math.min(end, details.contentY + direction * details.height * .8))
    }
    function copyName() {
        if (!command || waiting) return
        copyFeedback = host.backend.copyCommand(command.route) ? qsTr("Copied") : qsTr("Cannot copy")
        restore.restart()
    }
    onCommandChanged: {
        copyFeedback = ""
        details.contentY = 0
    }
    Timer { id: restore; interval: 1700; onTriggered: view.copyFeedback = "" }
    Shortcut {
        sequence: "Ctrl+Shift+C"
        enabled: view.visible && view.command !== null && !view.waiting && !view.host.modalOpen
        onActivated: view.copyName()
    }
    Shortcut {
        sequence: "PgDown"; enabled: view.visible && !view.host.modalOpen
        onActivated: view.scrollDetails(1)
    }
    Shortcut {
        sequence: "PgUp"; enabled: view.visible && !view.host.modalOpen
        onActivated: view.scrollDetails(-1)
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
        font.weight: Font.Medium
    }
    component CommandText: LabelLine {
        Layout.fillWidth: true
        font.family: view.host.mono
        font.pixelSize: view.host.compact ? 13 : 14
        wrapMode: Text.Wrap
        elide: Text.ElideNone
        lineHeight: 1.28
    }
    component TextButton: Rectangle {
        id: button
        required property string label
        signal clicked()
        implicitWidth: caption.implicitWidth + 24
        implicitHeight: 30
        radius: Math.min(5, view.host.backend.radius)
        color: hover.containsMouse ? "#343c49" : "#282e38"
        LabelLine {
            id: caption
            anchors.centerIn: parent
            text: button.label
            font.pixelSize: 13
            font.weight: Font.DemiBold
        }
        MouseArea {
            id: hover
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: button.clicked()
        }
        Accessible.role: Accessible.Button
        Accessible.name: label
        Accessible.onPressAction: clicked()
    }

    SearchBar {
        id: search
        owner: view
        name: qsTr("Search commands")
        prompt: qsTr("Search by command, action or alias")
        fieldName: "commandSearch"
    }

    Item {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Column {
            anchors.centerIn: parent
            spacing: 10
            visible: !view.command && !view.waiting
            LabelLine {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("No matching commands")
                font.pixelSize: 20; font.weight: Font.DemiBold
            }
            LabelLine {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Try a shorter word, like theme or audio.")
                color: view.host.muted
            }
        }
        RowLayout {
            anchors.fill: parent
            visible: view.command !== null
            spacing: view.inset
            ListView {
                id: list
                objectName: "commandList"
                Layout.preferredWidth: Math.floor(parent.width * .39)
                Layout.fillHeight: true
                clip: true
                spacing: 4
                boundsBehavior: Flickable.StopAtBounds
                model: view.matches
                highlightMoveDuration: 0
                ScrollBar.vertical: ScrollBar {
                    width: 8
                    policy: list.contentHeight > list.height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
                }
                delegate: Rectangle {
                    id: row
                    required property int index
                    required property int modelData
                    readonly property var item: view.rows[modelData] || ({})
                    width: ListView.view.width - 10
                    height: view.host.compact ? 54 : 62
                    radius: view.host.backend.radius
                    color: ListView.isCurrentItem ? "#252c36" : hit.containsMouse ? "#1b2028" : "transparent"
                    Rectangle {
                        visible: row.ListView.isCurrentItem
                        anchors.verticalCenter: parent.verticalCenter
                        width: 3; height: row.height - 18
                        color: view.accent
                    }
                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        x: 14; width: parent.width - 26
                        spacing: 4
                        LabelLine {
                            width: parent.width
                            text: (row.item.route || "").replace(/^omarchy /, "")
                            font.family: view.host.mono
                            font.pixelSize: view.host.compact ? 13 : 14
                            font.weight: Font.DemiBold
                            color: row.ListView.isCurrentItem ? view.accent : view.host.ink
                        }
                        Caption { width: parent.width; text: row.item.summary || "" }
                    }
                    MouseArea {
                        id: hit
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: { list.currentIndex = row.index; view.forceActiveFocus() }
                    }
                    Accessible.role: Accessible.ListItem
                    Accessible.name: item.route || ""
                    Accessible.selected: ListView.isCurrentItem
                    Accessible.onPressAction: list.currentIndex = index
                }
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: "#161a21"
                border.color: view.host.edge
                radius: view.host.backend.radius
                Flickable {
                    id: details
                    objectName: "commandDetails"
                    anchors.fill: parent
                    anchors.margins: view.inset
                    contentHeight: content.implicitHeight
                    contentWidth: width
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {
                        width: 8
                        policy: details.contentHeight > details.height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
                    }
                    ColumnLayout {
                        id: content
                        width: details.width - 10
                        spacing: view.host.compact ? 9 : 13
                        RowLayout {
                            Layout.fillWidth: true
                            Caption {
                                text: qsTr("Requires sudo")
                                color: "#ffcd85"
                                visible: view.command?.requires_sudo || false
                            }
                            Caption {
                                text: qsTr("Command")
                                visible: !view.command?.requires_sudo
                            }
                            Item { Layout.fillWidth: true }
                            TextButton {
                                objectName: "copyCommand"
                                label: view.copyFeedback || qsTr("Copy name")
                                onClicked: view.copyName()
                            }
                        }
                        CommandText {
                            objectName: "commandTitle"
                            text: view.command?.route || ""
                            color: view.accent
                            font.pixelSize: view.host.compact ? 17 : 20
                            font.weight: Font.Bold
                        }
                        LabelLine {
                            Layout.fillWidth: true
                            text: view.command?.summary || ""
                            wrapMode: Text.Wrap
                            elide: Text.ElideNone
                            lineHeight: 1.23
                        }
                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: view.host.edge }
                        Caption { text: qsTr("Arguments"); visible: !!view.command?.args }
                        CommandText { text: view.command?.args || ""; visible: !!text }
                        Caption { text: qsTr("Examples"); visible: (view.command?.examples.length || 0) > 0 }
                        Repeater {
                            model: view.command?.examples || []
                            CommandText {
                                required property string modelData
                                text: modelData
                            }
                        }
                        Caption { text: qsTr("Aliases"); visible: (view.command?.aliases.length || 0) > 0 }
                        CommandText {
                            text: (view.command?.aliases || []).join("\n")
                            visible: !!text
                        }
                        Caption { text: qsTr("Program") }
                        CommandText { text: view.command?.binary || ""; color: view.host.muted }
                    }
                }
            }
        }
    }
}
