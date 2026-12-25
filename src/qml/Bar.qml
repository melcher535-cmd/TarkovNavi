import QtQuick
import QtQuick.Controls.Basic
import "."

ScrollBar {
    id: b
    policy: ScrollBar.AsNeeded
    padding: 2
    contentItem: Rectangle {
        implicitWidth: b.hovered || b.pressed ? 7 : 5; radius: width / 2; color: Theme.secondary
        opacity: b.size < 1 && (b.active || b.hovered) ? 0.65 : 0
        Behavior on opacity { NumberAnimation { duration: 250 } }
    }
}
