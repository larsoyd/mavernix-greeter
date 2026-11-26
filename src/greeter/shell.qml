import QtQuick
import QtQuick.Window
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

    Loader {
        active: shell.previewMode
        sourceComponent: Window {
            width: 1120
            height: 680
            visible: true
            title: qsTr("Login Screen Preview")
            color: "black"
            onClosing: Qt.quit()

            Background {
                anchors.fill: parent
                theme: Controller.theme
                themeDir: Controller.themeDir
            }

            Stage {
                anchors.fill: parent
                focus: true
                Keys.onEscapePressed: Qt.quit()
            }

            Rectangle {
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.margins: 12
                radius: 6
                color: "#88000000"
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
            }
        }
    }
}
