import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import "."

Popup {
    id: p
    padding: 8; focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    // Der Klick auf den eigenen Knopf schließt schon beim Drücken; das Loslassen soll nicht gleich wieder öffnen.
    property double closedAt: 0
    onAboutToHide: closedAt = Date.now()
    function toggle() { if (visible) close(); else if (Date.now() - closedAt > 350) open() }
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 130 }
        NumberAnimation { property: "scale"; from: 0.94; to: 1; duration: 180; easing.type: Easing.OutCubic }
    }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 110 } }
    background: Item {
        RectangularShadow { anchors.fill: parent; radius: 16; blur: 36; offset: Qt.vector2d(0, 10); color: Theme.shadow }
        Rectangle { anchors.fill: parent; radius: 16; color: Theme.popover; border.width: 1; border.color: Theme.dark ? "#30ffffff" : "#18000000" }
    }
}
