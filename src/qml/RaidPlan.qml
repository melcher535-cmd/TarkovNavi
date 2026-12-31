import QtQuick
import "."

Rectangle {
    id: r
    readonly property var d: App.raidPlan
    height: 156; radius: 24; border.width: 1; border.color: Theme.separator
    gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Theme.dark ? "#1f3350" : "#dcebff" } GradientStop { position: 1; color: Theme.dark ? "#33244a" : "#f0e4ff" } }
    Txt { id: h; x: 20; y: 16; text: App.t.raidPlan; size: 17; weight: Font.Bold }
    Txt { anchors { left: h.right; leftMargin: 10; baseline: h.baseline; right: cov.left; rightMargin: 10 } elide: Text.ElideRight; text: r.d.source + " · " + App.t.raidPlanSub; size: 12; color: Theme.secondary }
    Txt { id: cov; anchors { right: parent.right; rightMargin: 20; baseline: h.baseline } text: r.d.covered + " " + App.t.of + " " + r.d.total + " " + App.t.targets; size: 12; weight: Font.DemiBold; color: Theme.accent }
    Row {
        x: 16; y: 50; width: parent.width - 32; spacing: 10
        Repeater {
            model: r.d.raids
            Rectangle {
                id: c
                required property var modelData
                required property int index
                width: (r.width - 32 - (r.d.raids.length - 1) * 10) / Math.max(3, r.d.raids.length); height: 90; radius: 18
                color: h2.hovered ? Theme.popover : Theme.glass; scale: h2.hovered ? 1.02 : 1
                Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                Behavior on color { ColorAnimation { duration: Theme.quick } }
                Rectangle { x: 12; y: 12; width: 26; height: 26; radius: 13; color: Theme.accent; Txt { anchors.centerIn: parent; text: c.index + 1; color: "#ffffff"; weight: Font.Bold; size: 12 } }
                Column {
                    x: 48; y: 12; width: parent.width - 58; spacing: 2
                    Txt { text: c.modelData.name; size: 14; weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight }
                    Txt { text: c.modelData.count + " " + (c.modelData.count === 1 ? App.t.target : App.t.targets); size: 12; color: Theme.accent; weight: Font.DemiBold }
                    Txt { text: c.modelData.titles; size: 11; color: Theme.secondary; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                }
                HoverHandler { id: h2; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: App.openRaid(c.modelData.map, c.modelData.quests) }
            }
        }
    }
}
