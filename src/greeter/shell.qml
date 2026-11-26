import QtQuick
import Quickshell

ShellRoot {
    id: shell

    readonly property bool previewMode: Quickshell.env("MAVERNIX_GREETER_PREVIEW") === "1"
    readonly property string mainName: Quickshell.env("MAVERNIX_GREETER_MAIN_OUTPUT") || ""

    function isMain(screen) {
        const all = Quickshell.screens
        const named = all.find(s => s.name === mainName)
        if (named)
            return screen === named
        const leftmost = all.slice().sort((a, b) => a.x - b.x || a.y - b.y)[0]
        return screen === leftmost
    }

    Variants {
        model: shell.previewMode ? [] : Quickshell.screens
        LoginScreen {
            required property var modelData
            screen: modelData
            main: shell.isMain(modelData)
        }
    }

    Variants {
        model: shell.previewMode ? [1] : []
        FloatingWindow {
            id: previewWin
            implicitWidth: 1120
            implicitHeight: 680
            minimumSize: Qt.size(800, 500)
            visible: true
            title: qsTr("Login Screen Preview")
            color: "black"
            onClosed: Qt.quit()

            Background {
                anchors.fill: parent
                theme: Controller.theme
                themeDir: Controller.themeDir
            }

            Stage {
                anchors.fill: parent
                focus: true
            }

            Rectangle {
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.margins: 12
                radius: 6
                color: closeArea.containsMouse ? "#b0000000" : "#88000000"
                width: previewHint.implicitWidth + 18
                height: previewHint.implicitHeight + 10

                Text {
                    id: previewHint
                    anchors.centerIn: parent
                    text: qsTr("Preview — Press Esc to close")
                    color: "#e6ffffff"
                    font.family: Controller.theme.fonts.family
                    font.pixelSize: 12
                }

                MouseArea {
                    id: closeArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: Qt.quit()
                }
            }
        }
    }
}
