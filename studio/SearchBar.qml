pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

Rectangle {
    id: bar
    required property var owner
    required property string prompt
    required property string name
    required property string fieldName
    readonly property bool editing: input.activeFocus
    property alias text: input.text
    Layout.fillWidth: true
    implicitHeight: owner.host.compact ? 46 : 54
    color: "#181c23"
    radius: owner.host.backend.radius
    border.color: editing ? owner.accent : owner.host.edge

    function focusSearch() {
        if (!visible) return
        input.forceActiveFocus()
        input.selectAll()
    }
    function clear() {
        input.clear()
        input.focus = false
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 16
        anchors.rightMargin: 12
        spacing: 13
        Item {
            implicitWidth: 18
            implicitHeight: 18
            Rectangle {
                width: 13; height: 13; radius: 7
                color: "transparent"; border.width: 2; border.color: bar.owner.host.muted
            }
            Rectangle {
                x: 10; y: 13; width: 8; height: 2
                rotation: 45; color: bar.owner.host.muted
            }
        }
        TextInput {
            id: input
            objectName: bar.fieldName
            Layout.fillWidth: true
            Layout.fillHeight: true
            maximumLength: 180
            clip: true
            color: bar.owner.host.ink
            selectedTextColor: "#101216"
            selectionColor: bar.owner.accent
            font.pixelSize: bar.owner.host.compact ? 15 : 17
            verticalAlignment: TextInput.AlignVCenter
            selectByMouse: true
            Accessible.name: bar.name
            onTextChanged: bar.owner.filter()
            Keys.onUpPressed: bar.owner.step(-1)
            Keys.onDownPressed: bar.owner.step(1)
            Keys.onEscapePressed: bar.owner.forceActiveFocus()
            onAccepted: bar.owner.forceActiveFocus()
            Text {
                anchors.fill: parent
                visible: !input.text && !input.preeditText
                color: bar.owner.host.muted
                text: bar.prompt
                textFormat: Text.PlainText
                verticalAlignment: Text.AlignVCenter
                font.pixelSize: input.font.pixelSize
                elide: Text.ElideRight
            }
        }
        Rectangle {
            visible: input.text.length > 0
            implicitWidth: caption.implicitWidth + 24
            implicitHeight: 30
            radius: Math.min(5, bar.owner.host.backend.radius)
            color: hit.containsMouse ? "#343c49" : "#282e38"
            Text {
                id: caption
                anchors.centerIn: parent
                text: qsTr("Clear")
                color: bar.owner.host.ink
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }
            function clearInput() { input.clear(); input.forceActiveFocus() }
            MouseArea {
                id: hit
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: parent.clearInput()
            }
            Accessible.role: Accessible.Button
            Accessible.name: caption.text
            Accessible.onPressAction: clearInput()
        }
        Text {
            text: bar.owner.host.number(bar.owner.matches.length) + " / " + bar.owner.host.number(bar.owner.rows.length)
            color: bar.owner.host.muted
            font.family: bar.owner.host.mono
            font.pixelSize: 12
        }
    }
}
