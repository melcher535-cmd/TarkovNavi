import QtQuick
import "."

Item {
    id: c
    property bool checked: false
    property color tint: Theme.accent
    property int size: 22
    signal toggled()
    width: size + 10; height: size + 10
    Accessible.role: Accessible.CheckBox; Accessible.checked: checked
    Rectangle {
        anchors.centerIn: parent; width: c.size; height: c.size; radius: height / 2
        color: c.checked ? c.tint : "transparent"
        border.width: c.checked ? 0 : 1.6; border.color: ma.containsMouse ? c.tint : Theme.tertiary
        Behavior on color { ColorAnimation { duration: Theme.quick } }
        Icon {
            anchors.centerIn: parent; name: "check"; color: "#ffffff"; size: c.size - 8
            scale: c.checked ? 1 : 0
            Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutBack } }
        }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: c.toggled() }
}
