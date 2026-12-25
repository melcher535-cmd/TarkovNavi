import QtQuick
import "."

Rectangle {
    id: r
    property string text
    property string sub
    property string icon
    property color iconColor: Theme.label
    property bool checked: false
    property bool keepOpen: false
    signal clicked()
    implicitHeight: Math.max(34, col.implicitHeight + 14)
    radius: 9; color: ma.containsMouse ? Theme.fill : "transparent"
    Accessible.role: Accessible.MenuItem; Accessible.name: text
    Icon { id: ic; visible: r.icon; name: r.icon; color: r.iconColor; size: 16; x: 10; anchors.verticalCenter: parent.verticalCenter }
    Column {
        id: col
        anchors { left: parent.left; leftMargin: r.icon ? 36 : 12; right: ck.left; rightMargin: 6; verticalCenter: parent.verticalCenter }
        Txt { text: r.text; width: parent.width; elide: Text.ElideRight; weight: Font.Medium }
        Txt { visible: r.sub; text: r.sub; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; size: 11; color: Theme.secondary }
    }
    Icon { id: ck; name: "check"; color: Theme.accent; opacity: r.checked ? 1 : 0; anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: r.clicked() }
}
