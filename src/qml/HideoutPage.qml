import QtQuick
import "."

Column {
    id: p
    spacing: 14
    Txt { text: App.t.hideoutSub; color: Theme.secondary }
    Grid {
        id: g
        width: parent.width; spacing: 12; columns: Math.max(2, Math.floor(width / 280))
        Repeater {
            model: App.stations
            Rectangle {
                id: c
                required property var modelData
                readonly property bool full: modelData.level >= modelData.max
                width: (g.width - (g.columns - 1) * 12) / g.columns; height: 66; radius: 18; color: Theme.dark ? "#29292d" : "#ffffff"; border.width: 1; border.color: Theme.separator
                Column {
                    anchors { left: parent.left; leftMargin: 16; right: st.left; rightMargin: 8; verticalCenter: parent.verticalCenter } spacing: 7
                    Txt { text: c.modelData.name; weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight }
                    Row { spacing: 4; Repeater { model: c.modelData.max; Rectangle { required property int index; width: 16; height: 5; radius: 3; color: index < c.modelData.level ? (c.full ? Theme.green : Theme.accent) : Theme.fillHover; Behavior on color { ColorAnimation { duration: Theme.smooth } } } } }
                }
                Stepper { id: st; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } value: c.modelData.level; to: c.modelData.max; onMoved: v => App.setStation(c.modelData.id, v) }
            }
        }
    }
}
