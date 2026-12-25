import QtQuick
import "."

Item {
    id: t
    property bool on: false
    signal toggled()
    implicitWidth: 40; implicitHeight: 24
    Accessible.role: Accessible.CheckBox; Accessible.checked: on
    Rectangle { anchors.fill: parent; radius: 12; color: t.on ? Theme.green : Theme.fillHover; Behavior on color { ColorAnimation { duration: Theme.quick } } }
    Rectangle {
        width: 20; height: 20; radius: 10; y: 2; x: t.on ? 18 : 2; color: "#ffffff"
        Behavior on x { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: t.toggled() }
}
