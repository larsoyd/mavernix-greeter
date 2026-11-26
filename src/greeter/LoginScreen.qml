import QtQuick
import Quickshell
import Quickshell.Wayland
import "Theme.js" as Theme

PanelWindow {
    id: win

    property bool main: false
    readonly property var theme: Controller.theme
    readonly property bool instantFadeIn: Quickshell.env("MAVERNIX_GREETER_NO_FADE") === "1"
                                       || (theme.animation.fade_in_ms ?? 240) <= 0
    property bool entered: false
    readonly property bool leaving: Controller.phase === "leaving"
                                    || Controller.phase === "launching"
                                    || Controller.phase === "launched"

    anchors { left: true; right: true; top: true; bottom: true }
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "mavernix-greeter"
    WlrLayershell.keyboardFocus: main ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    color: "black"

    function startEntrance() {
        if (entered)
            return
        entered = true
        if (instantFadeIn) {
            curtain.opacity = 0
            content.opacity = 1
            content.scale = 1.0
        } else {
            enterAnim.start()
        }
    }

    readonly property bool sceneReady: Controller.themeReady && Controller.usersLoaded && bg.ready
    onSceneReadyChanged: if (sceneReady) startEntrance()

    Timer {
        interval: 350
        running: !win.entered
        onTriggered: win.startEntrance()
    }

    Background {
        id: bg
        anchors.fill: parent
        theme: win.theme
        themeDir: Controller.themeDir
    }

    Item {
        id: content
        anchors.fill: parent
        visible: win.main && Controller.themeReady && Controller.usersLoaded
        opacity: win.instantFadeIn ? 1 : 0
        scale: win.instantFadeIn ? 1.0 : 0.985
        transformOrigin: Item.Center

        Stage {
            anchors.fill: parent
            focus: true
        }
    }

    // every screen starts and ends on pure #000000, matching Mavernix's entry and logout curtains
    Rectangle {
        id: curtain
        anchors.fill: parent
        color: "black"
        opacity: win.instantFadeIn ? 0 : 1

        // keep the pointer hidden while dipping to black and holding until compositor shutdown
        MouseArea {
            anchors.fill: parent
            visible: win.leaving
            hoverEnabled: true
            acceptedButtons: Qt.AllButtons
            cursorShape: Qt.BlankCursor
        }
    }

    ParallelAnimation {
        id: enterAnim
        NumberAnimation {
            target: curtain
            property: "opacity"
            to: 0
            duration: win.theme.animation.fade_in_ms ?? 240
            easing.type: Easing.OutQuad
        }
        NumberAnimation {
            target: content
            property: "opacity"
            to: 1
            duration: win.theme.animation.fade_in_ms ?? 240
            easing.type: Easing.OutQuad
        }
        NumberAnimation {
            target: content
            property: "scale"
            to: 1.0
            duration: (win.theme.animation.fade_in_ms ?? 240) + 40
            easing.type: Easing.OutCubic
        }
    }

    // Staged exit: UI chrome dissolves smoothly, overlapping the dip to pure black
    ParallelAnimation {
        id: exitAnim
        NumberAnimation {
            target: content
            property: "opacity"
            to: 0
            duration: win.theme.handoff.style === "instant" ? 40 : 120
            easing.type: Easing.InQuad
        }
        NumberAnimation {
            target: content
            property: "scale"
            to: win.theme.handoff.style === "instant" ? 1.0 : 0.975
            duration: win.theme.handoff.style === "instant" ? 40 : 140
            easing.type: Easing.InQuad
        }
        SequentialAnimation {
            PauseAnimation { duration: win.theme.handoff.style === "instant" ? 0 : 60 }
            NumberAnimation {
                target: curtain
                property: "opacity"
                to: 1
                duration: win.theme.animation.fade_ms
                easing.type: Easing.InOutQuad
            }
            // let every 60 Hz output present pure black before starting the session
            PauseAnimation { duration: 35 }
        }
        onFinished: if (win.main) Controller.dispatch({ type: "faded" })
    }

    Connections {
        target: Controller
        function onFadeOut() {
            enterAnim.stop()
            exitAnim.start()
        }
        function onFadeIn() {
            exitAnim.stop()
            curtain.opacity = 0
            content.opacity = 1
            content.scale = 1.0
        }
    }
}
