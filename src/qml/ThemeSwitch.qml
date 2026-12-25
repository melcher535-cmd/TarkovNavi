import QtQuick
import QtQuick.Window
import "."

// Ein Klick wechselt zwischen Hell und Dunkel; "Auto" gibt es in den Einstellungen.
Item {
    id: s
    implicitWidth: 60; implicitHeight: 32
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox; Accessible.checked: Theme.dark; Accessible.name: App.t.appearance
    function flip() { Window.window.setTheme(Theme.dark ? "light" : "dark", s) }
    Keys.onSpacePressed: flip()
    Rectangle {
        anchors.fill: parent; radius: height / 2
        color: Theme.dark ? "#3a3560" : "#bfe0fb"
        border.width: s.activeFocus ? 2 : 0; border.color: Theme.accent
        Behavior on color { ColorAnimation { duration: 320 } }
        Repeater {   // Sterne
            model: [[13, 9, 2.5], [20, 19, 2], [27, 11, 1.8], [10, 21, 1.6]]
            Rectangle { required property var modelData; x: modelData[0]; y: modelData[1]; width: modelData[2]; height: width; radius: width; color: "#ffffff"; opacity: Theme.dark ? 0.9 : 0; Behavior on opacity { NumberAnimation { duration: 320 } } }
        }
        Rectangle {
            id: knob
            width: 26; height: 26; radius: 13; y: 3; x: Theme.dark ? 31 : 3
            color: Theme.dark ? "#f2f2f7" : "#ffb800"; scale: ma.pressed ? 0.9 : ma.containsMouse ? 1.06 : 1
            Behavior on x { NumberAnimation { duration: 380; easing.type: Easing.OutBack; easing.overshoot: 1.3 } }
            Behavior on color { ColorAnimation { duration: 320 } }
            Behavior on scale { NumberAnimation { duration: 120 } }
            rotation: Theme.dark ? 0 : -180
            Behavior on rotation { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            Icon { anchors.centerIn: parent; size: 16; name: Theme.dark ? "moon" : "sun"; color: Theme.dark ? "#3a3560" : "#ffffff" }
        }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: s.flip() }
}
