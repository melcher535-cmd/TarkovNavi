import QtQuick
import "."

// Squad-Abgleich: beste gemeinsame Karte und gemeinsame Quests.
Rectangle {
    id: p
    readonly property var d: App.match
    visible: d.maps.length > 0
    height: c.height + 36; radius: 22; color: Theme.dark ? "#29292d" : "#ffffff"; border.width: 1; border.color: Theme.separator
    Column {
        id: c
        x: 18; y: 18; width: parent.width - 36; spacing: 10
        Txt { text: App.t.match; size: 17; weight: Font.Bold }
        Repeater { model: p.d.maps; Item { id: m; required property var modelData; required property int index; width: c.width; height: 42
            Txt { text: m.modelData.name; weight: Font.DemiBold; size: 14; color: m.index === 0 ? Theme.orange : Theme.label } Tag { visible: m.modelData.all; x: 190; text: App.t.matchAll; tint: Theme.green }
            Txt { anchors.right: parent.right; text: m.modelData.n + " " + App.t.quests; size: 12; color: Theme.secondary }
            Rectangle { y: 25; width: parent.width; height: 6; radius: 3; color: Theme.fill; Rectangle { height: 6; radius: 3; color: m.index === 0 ? Theme.orange : Theme.accent; width: parent.width * m.modelData.f } }
            HoverHandler { cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: App.selectMap(m.modelData.id) } } }
        Txt { visible: p.d.quests.length > 0; text: App.t.matchQuests; weight: Font.DemiBold; topPadding: 6 }
        Repeater { model: p.d.quests.slice(0, 12); Item { id: q; required property var modelData; width: c.width; height: 32
            Column { width: parent.width - 100; Txt { text: q.modelData.name; weight: Font.Medium; width: parent.width; elide: Text.ElideRight } Txt { text: q.modelData.who + (q.modelData.maps ? " · " + q.modelData.maps : ""); size: 11; color: Theme.secondary; width: parent.width; elide: Text.ElideRight } }
            Tag { visible: q.modelData.all; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: App.t.matchAll; tint: Theme.green } } }
        Txt { text: App.t.matchSub; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap }
    }
}
