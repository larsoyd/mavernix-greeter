import QtQuick
import "Theme.js" as Theme

Row {
    id: statusBar

    required property var theme
    property var statusInfo: ({})

    readonly property var cfg: theme.status ?? ({})
    readonly property var clockCfg: theme.clock ?? ({})
    readonly property var layouts: Array.isArray(statusInfo.layouts) ? statusInfo.layouts : []
    readonly property var battery: statusInfo.battery ?? ({ present: false, percentage: 0, charging: false })
    readonly property bool showKeyboard: (cfg.keyboard ?? true) && layouts.length > 1
    readonly property bool showBattery: (cfg.battery ?? true) && (battery.present === true)
    readonly property bool showClock: clockCfg.visible ?? true

    spacing: 10
    layoutDirection: Qt.LeftToRight

    // Keyboard layout indicator (when multiple layouts are configured)
    Rectangle {
        visible: statusBar.showKeyboard
        anchors.verticalCenter: parent.verticalCenter
        width: kbLabel.implicitWidth + 10
        height: kbLabel.implicitHeight + 2
        radius: 3
        color: "#22ffffff"
        border.width: 1
        border.color: "#44ffffff"

        ShadowText {
            id: kbLabel
            anchors.centerIn: parent
            theme: statusBar.theme
            text: (statusBar.layouts[0] || "").toUpperCase()
            font.pixelSize: Math.max(11, statusBar.theme.fonts.clock_size - 2)
            font.bold: true
            color: Theme.color(statusBar.theme.colors.clock) ?? "white"
            shadowColor: Theme.color(statusBar.theme.colors.label_shadow) ?? "transparent"
            shadowY: 1
        }
    }

    // Battery status (laptops only)
    Row {
        visible: statusBar.showBattery
        anchors.verticalCenter: parent.verticalCenter
        spacing: 4

        Item {
            width: 22
            height: 11
            anchors.verticalCenter: parent.verticalCenter

            Rectangle {
                x: 0
                y: 0
                width: 19
                height: 11
                radius: 2
                color: "transparent"
                border.width: 1
                border.color: Theme.color(statusBar.theme.colors.clock) ?? "white"

                Rectangle {
                    x: 2
                    y: 2
                    height: 7
                    width: Math.max(1, Math.round(15 * Math.min(100, Math.max(0, statusBar.battery.percentage)) / 100))
                    radius: 1
                    color: statusBar.battery.percentage <= 15 && !statusBar.battery.charging
                         ? (Theme.color(statusBar.theme.colors.error) ?? "#e0443e")
                         : (Theme.color(statusBar.theme.colors.clock) ?? "white")
                }
            }
            Rectangle {
                x: 20
                y: 3
                width: 2
                height: 5
                radius: 1
                color: Theme.color(statusBar.theme.colors.clock) ?? "white"
            }
        }

        ShadowText {
            theme: statusBar.theme
            text: (statusBar.battery.charging ? "⚡" : "") + statusBar.battery.percentage + "%"
            font.pixelSize: Math.max(11, statusBar.theme.fonts.clock_size - 1)
            color: Theme.color(statusBar.theme.colors.clock) ?? "white"
            shadowColor: Theme.color(statusBar.theme.colors.label_shadow) ?? "transparent"
            shadowY: 1
        }
    }

    Clock {
        id: clock
        visible: statusBar.showClock
        anchors.verticalCenter: parent.verticalCenter
        theme: statusBar.theme
        statusInfo: statusBar.statusInfo
    }
}
