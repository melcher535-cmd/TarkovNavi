import QtQuick
import "."

Rectangle {
    id: f
    property alias text: input.text
    property string placeholder
    implicitHeight: 34; radius: height / 2; color: Theme.fill
    border.width: input.activeFocus ? 2 : 0; border.color: Theme.accent
    Icon { id: ic; name: "search"; color: Theme.secondary; size: 15; x: 11; anchors.verticalCenter: parent.verticalCenter }
    TextInput {
        id: input
        anchors { left: ic.right; right: clear.left; leftMargin: 7; rightMargin: 4; verticalCenter: parent.verticalCenter }
        color: Theme.label; font.family: Theme.font; font.pixelSize: 13; clip: true; selectByMouse: true; selectionColor: Theme.accent
        activeFocusOnTab: true
        Accessible.name: f.placeholder
        Txt { visible: !input.text; text: f.placeholder; color: Theme.secondary }
        Keys.onEscapePressed: { text = ""; focus = false }
    }
    Btn { id: clear; visible: input.text; icon: "x"; style: "plain"; tint: Theme.secondary; implicitHeight: 26; size: 11; anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter } onClicked: input.text = "" }
}
