pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var host
    property var report: ({})
    property int selected: 0
    readonly property var checks: report.checks || []
    // Keep the six rows alive across refreshes. Qt 6.4 can remeasure a
    // previous layout during a resize after a model reset.
    readonly property int checkCount: 6
    readonly property var item: checks[selected] || null
    readonly property string currentId: item ? item.id : ""
    readonly property string stateName: item ? item.status : ""
    property bool copied: false
    readonly property int inset: host.compact ? 15 : 24
    readonly property color accent: host.backend.accent.hslLightness < .42
                                    ? Qt.lighter(host.backend.accent, 1.65) : host.backend.accent
    spacing: host.compact ? 14 : 22

    function populate(data) {
        report = data
        let first = checks.findIndex(row => row.status === "review")
        if (first < 0) first = checks.findIndex(row => row.status === "unavailable")
        selected = Math.max(0, first)
    }
    function step(delta) {
        selected = Math.max(0, Math.min(checks.length - 1, selected + delta))
    }
    function statusColor(status) {
        if (status === "review") return "#ffbd78"
        if (status === "ok") return "#7bdcb1"
        return host.muted
    }
    function statusName(status) {
        if (status === "review") return qsTr("Review")
        if (status === "ok") return qsTr("Passed")
        return qsTr("Unavailable")
    }
    function titleFor(id) {
        switch (id) {
        case "tools": return qsTr("Desktop tools")
        case "packages": return qsTr("Package consistency")
        case "hyprland_errors": return qsTr("Hyprland configuration")
        case "root_free_mib": return qsTr("Root disk space")
        case "system_services": return qsTr("System services")
        case "user_services": return qsTr("User services")
        default: return ""
        }
    }
    function reading() {
        if (!item) return ""
        if (stateName === "unavailable") return qsTr("No result")
        const count = host.number(item.value)
        switch (currentId) {
        case "tools": return stateName === "ok" ? qsTr("All tools found") : qsTr("Missing tools  %1").arg(count)
        case "packages": return stateName === "ok" ? qsTr("Check passed") : qsTr("Check failed")
        case "hyprland_errors": return qsTr("Error lines  %1").arg(count)
        case "root_free_mib": return qsTr("%1 GiB free").arg(host.number(Math.floor(item.value * 10 / 1024) / 10, 1))
        default: return qsTr("Failed services  %1").arg(count)
        }
    }
    function explanation() {
        if (!item) return ""
        if (stateName === "unavailable") {
            switch (currentId) {
            case "packages": return qsTr("Check that pacman is installed and the local package database is readable.")
            case "hyprland_errors": return qsTr("Open Studio in a running Hyprland session and check that hyprctl is installed.")
            case "root_free_mib": return qsTr("Check that GNU df can read the root filesystem.")
            case "user_services": return qsTr("Retry in a desktop session with a running user service manager.")
            default: return qsTr("Check that systemctl can reach the system service manager.")
            }
        }
        const ok = stateName === "ok"
        switch (currentId) {
        case "tools": return ok ? qsTr("Omarchy, hyprctl, pacman, df and systemctl are on the search path.") :
            qsTr("Restore these tools or check your PATH. Missing tools include %1.").arg(report.missing_tools.join(", "))
        case "packages": return ok ? qsTr("Pacman completed its local dependency and database check.") :
            qsTr("Review pacman output for missing dependencies, conflicts or an unreadable package database.")
        case "hyprland_errors": return ok ? qsTr("Hyprland currently reports no configuration errors.") :
            qsTr("Inspect the errors locally. Check the first reported line in your Hyprland configuration before making changes.")
        case "root_free_mib": return ok ?
            qsTr("Available space meets the %1 GiB target for Omarchy updates.").arg(host.number(report.minimum_free_mib / 1024)) :
            qsTr("Free up space on the root filesystem before updating Omarchy. Aim for at least %1 GiB available.").arg(host.number(report.minimum_free_mib / 1024))
        default: return ok ? qsTr("The service manager reports no failed services in this scope.") :
            qsTr("List the failed services locally and inspect their status before deciding whether to restart them.")
        }
    }
    function diagnostic() {
        switch (currentId) {
        case "tools": return "command -v omarchy hyprctl pacman df systemctl"
        case "packages": return "pacman -Dk"
        case "hyprland_errors": return "hyprctl configerrors"
        case "root_free_mib": return "df -h /"
        case "system_services": return "systemctl --system --failed --type=service"
        case "user_services": return "systemctl --user --failed --type=service"
        default: return ""
        }
    }
    // The selectable hint is a fixed command. No captured output, paths or
    // service names ever become part of the clipboard value.
    function copyHint() {
        if (!item) return
        command.selectAll()
        command.copy()
        command.deselect()
        copied = true
        restore.restart()
    }
    onCurrentIdChanged: copied = false
    Timer { id: restore; interval: 1700; onTriggered: view.copied = false }
    Shortcut {
        sequence: "Ctrl+Shift+C"
        context: Qt.ApplicationShortcut
        enabled: view.visible && !view.host.modalOpen
        onActivated: view.copyHint()
    }

    component LabelLine: Text {
        color: view.host.ink
        textFormat: Text.PlainText
        font.pixelSize: 14
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }
    component Status: RowLayout {
        required property string status
        property int count: -1
        spacing: 7
        Rectangle { width: 8; height: 8; radius: 4; color: view.statusColor(parent.status) }
        LabelLine {
            color: view.statusColor(parent.status)
            text: parent.count < 0 && parent.status === "ok" ? qsTr("OK") :
                  view.statusName(parent.status) + (parent.count < 0 ? "" : "  " + view.host.number(parent.count))
            font.pixelSize: view.host.compact ? 12 : 13
            font.weight: Font.DemiBold
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: view.host.compact ? 14 : 24
        LabelLine {
            text: "Blood Doctor"
            font.pixelSize: view.host.compact ? 23 : 28
            font.weight: Font.Bold
        }
        Item { Layout.fillWidth: true }
        Status { status: "ok"; count: view.report.passed || 0 }
        Status { status: "review"; count: view.report.review || 0 }
        Status { status: "unavailable"; count: view.report.unavailable || 0 }
    }
    RowLayout {
        spacing: 5
        Layout.fillWidth: true
        Repeater {
            model: view.checkCount
            Rectangle {
                required property int index
                Layout.fillWidth: true
                implicitHeight: 4
                color: view.statusColor(view.checks[index]?.status)
                radius: 2
            }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: view.inset
        ColumnLayout {
            Layout.fillHeight: true
            Layout.preferredWidth: Math.round(view.width * .42)
            Layout.maximumWidth: Layout.preferredWidth
            spacing: 4
            Repeater {
                model: view.checkCount
                Rectangle {
                    id: row
                    required property int index
                    readonly property var result: view.checks[index] || ({ id: "", status: "" })
                    readonly property bool picked: index === view.selected
                    objectName: "check-" + result.id
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredHeight: 1
                    radius: Math.min(5, view.host.backend.radius)
                    color: picked ? "#262c36" : hit.containsMouse ? "#1b2028" : "#15181d"
                    Rectangle {
                        visible: row.picked
                        width: 3; height: parent.height - 18
                        anchors.verticalCenter: parent.verticalCenter
                        color: view.accent
                    }
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: view.host.compact ? 10 : 16
                        anchors.rightMargin: view.host.compact ? 10 : 16
                        LabelLine {
                            text: view.titleFor(row.result.id)
                            Layout.fillWidth: true
                            font.pixelSize: view.host.compact ? 13 : 15
                            font.weight: Font.DemiBold
                            color: row.picked ? view.accent : view.host.ink
                        }
                        Status { status: row.result.status }
                    }
                    MouseArea {
                        id: hit
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: view.selected = row.index
                    }
                    Accessible.role: Accessible.ListItem
                    Accessible.name: view.titleFor(result.id) + " " + view.statusName(result.status)
                    Accessible.onPressAction: view.selected = row.index
                }
            }
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: "#171b21"
            border.color: view.host.edge
            radius: view.host.backend.radius
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: view.inset
                spacing: view.host.compact ? 10 : 15
                LabelLine {
                    text: view.titleFor(view.currentId)
                    font.weight: Font.DemiBold
                    color: view.host.muted
                }
                LabelLine {
                    objectName: "doctorResult"
                    text: view.reading()
                    color: view.statusColor(view.stateName)
                    font.weight: Font.Bold
                    font.pixelSize: view.host.compact ? 24 : 30
                    Layout.fillWidth: true
                }
                LabelLine {
                    text: view.explanation()
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                    lineHeight: 1.25
                }
                Item { Layout.fillHeight: true }
                Rectangle { Layout.fillWidth: true; height: 1; color: view.host.edge }
                RowLayout {
                    Layout.fillWidth: true
                    LabelLine {
                        Layout.fillWidth: true
                        text: qsTr("Inspect in a terminal")
                        font.weight: Font.DemiBold
                    }
                    Rectangle {
                        objectName: "copyDiagnostic"
                        implicitWidth: caption.implicitWidth + 26
                        implicitHeight: 30
                        color: copyHit.containsMouse ? "#343c49" : "#282e38"
                        radius: Math.min(5, view.host.backend.radius)
                        LabelLine {
                            id: caption
                            anchors.centerIn: parent
                            text: view.copied ? qsTr("Copied") : qsTr("Copy command")
                            font.weight: Font.DemiBold
                            font.pixelSize: 13
                        }
                        MouseArea {
                            id: copyHit
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: view.copyHint()
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: caption.text
                        Accessible.onPressAction: view.copyHint()
                    }
                }
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: command.implicitHeight + 22
                    color: "#101216"
                    radius: view.host.backend.radius
                    TextEdit {
                        id: command
                        objectName: "doctorCommand"
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.margins: 12
                        anchors.verticalCenter: parent.verticalCenter
                        text: view.diagnostic()
                        textFormat: TextEdit.PlainText
                        font.family: view.host.mono
                        font.pixelSize: view.host.compact ? 12 : 14
                        wrapMode: TextEdit.Wrap
                        color: view.accent
                        readOnly: true
                        selectByMouse: true
                        selectionColor: view.accent
                        selectedTextColor: "#101216"
                    }
                }
                LabelLine {
                    text: qsTr("Keep detailed output private. It can contain local names and paths.")
                    Layout.fillWidth: true
                    color: view.host.muted
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
            }
        }
    }
}
