import QtQuick
import "."

Grid {
    id: g
    columns: 4; spacing: 14
    Repeater {
        model: App.achievements
        Rectangle {
            id: a
            required property var modelData
            required property int index
            width: (g.width - 42) / 4; height: 148; radius: 22; color: Theme.dark ? "#29292d" : "#ffffff"; border.width: modelData.on ? 1.6 : 1; border.color: modelData.on ? Theme.orange : Theme.separator
            property real enter: 0
            opacity: enter * (modelData.on ? 1 : 0.7); scale: 0.92 + 0.08 * enter
            Component.onCompleted: ea.start()
            SequentialAnimation { id: ea; PauseAnimation { duration: Theme.moving ? 22 * a.index : 0 } NumberAnimation { target: a; property: "enter"; to: 1; duration: Theme.moving ? 320 : 0; easing.type: Easing.OutBack } }
            Rectangle { x: 16; y: 16; width: 46; height: 46; radius: 23; color: a.modelData.on ? Theme.orange : Theme.fill; Icon { anchors.centerIn: parent; name: a.modelData.icon; size: 23; color: a.modelData.on ? "#ffffff" : Theme.tertiary } }
            Txt { anchors { right: parent.right; rightMargin: 16 } y: 28; text: a.modelData.on ? "✓" : a.modelData.value + "/" + a.modelData.goal; size: 13; weight: Font.Bold; color: a.modelData.on ? Theme.orange : Theme.secondary }
            Column { x: 16; y: 74; width: parent.width - 32; spacing: 3; Txt { text: a.modelData.title; size: 15; weight: Font.Bold; width: parent.width; elide: Text.ElideRight } Txt { text: a.modelData.sub; size: 11; color: Theme.secondary; width: parent.width; elide: Text.ElideRight } }
            Rectangle { x: 16; y: 126; width: parent.width - 32; height: 6; radius: 3; color: Theme.fill; Rectangle { height: 6; radius: 3; color: Theme.orange; width: parent.width * (a.modelData.on ? 1 : a.modelData.value / a.modelData.goal) } }
        }
    }
}
