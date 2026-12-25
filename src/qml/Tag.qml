import QtQuick
import "."

Rectangle {
    property string text
    property color tint: Theme.secondary
    implicitWidth: l.implicitWidth + 14; implicitHeight: 20; radius: 10
    color: Qt.rgba(tint.r, tint.g, tint.b, 0.18)
    Txt { id: l; anchors.centerIn: parent; text: parent.text; size: 11; weight: Font.DemiBold; color: parent.tint }
}
