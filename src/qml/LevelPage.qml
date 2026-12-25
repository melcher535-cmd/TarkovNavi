import QtQuick
import QtQuick.Controls.Basic
import "."

Item {
    id: p
    readonly property var d: visible ? App.levels : ({ rows: [] })
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    Rectangle {
        id: hd
        width: parent.width; height: 112; radius: 24; border.width: 1; border.color: Theme.separator
        gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Theme.dark ? "#3d2f14" : "#fff0d6" } GradientStop { position: 1; color: Theme.dark ? "#33244a" : "#f0e4ff" } }
        Column { x: 26; anchors.verticalCenter: parent.verticalCenter; spacing: 8
            Row { spacing: 14; Txt { text: App.t.levelTo; size: 20; weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
                Btn { icon: "minus"; anchors.verticalCenter: parent.verticalCenter; onClicked: App.setLevelGoal(p.d.goal - 1) } Txt { text: p.d.goal || ""; size: 32; weight: Font.Bold } Btn { icon: "plus"; anchors.verticalCenter: parent.verticalCenter; onClicked: App.setLevelGoal(p.d.goal + 1) } }
            Txt { visible: !!p.d.flea; text: App.t.levelFlea; size: 12; color: Theme.orange; weight: Font.Medium } }
        Column { anchors { right: parent.right; rightMargin: 26; verticalCenter: parent.verticalCenter } spacing: 6
            Row { anchors.right: parent.right; spacing: 10; Txt { text: App.t.yourLevel; color: Theme.secondary; anchors.verticalCenter: parent.verticalCenter } Stepper { value: App.level; from: 1; to: 79; onMoved: v => App.setLevel(v) } }
            Rectangle { anchors.right: parent.right; width: 210; height: 7; radius: 4; color: Theme.fillHover; Rectangle { height: 7; radius: 4; color: Theme.orange; width: parent.width * (p.d.f || 0) } }
            Txt { anchors.right: parent.right; text: (p.d.need || "0") + " " + App.t.levelNeed; size: 12; color: Theme.secondary } }
    }
    ListView {
        id: lv
        y: 126; width: parent.width + 12; height: parent.height - 126; clip: true; spacing: 8; model: p.d.rows; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        delegate: Rectangle {
            id: q
            required property var modelData
            required property int index
            width: lv.width - 12; height: 62; radius: 18; color: qh.hovered ? (Theme.dark ? "#333338" : "#f7f7fa") : p.card; border.width: 1; border.color: Theme.separator
            Rectangle { x: 16; width: 32; height: 32; radius: 16; color: q.modelData.active ? Theme.orange : Theme.accent; anchors.verticalCenter: parent.verticalCenter; Txt { anchors.centerIn: parent; text: q.index + 1; color: "#ffffff"; weight: Font.Bold } }
            Column { x: 62; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 300; spacing: 2; Txt { text: q.modelData.name; size: 14; weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight } Txt { text: q.modelData.trader + " · " + q.modelData.maps; size: 12; color: Theme.secondary; width: parent.width; elide: Text.ElideRight } }
            Tag { visible: q.modelData.active; anchors { right: parent.right; rightMargin: 180; verticalCenter: parent.verticalCenter } text: App.t.active; tint: Theme.orange }
            Column { anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter } Txt { anchors.right: parent.right; text: "+" + q.modelData.xp + " XP"; weight: Font.Bold; size: 15; color: Theme.green } Txt { anchors.right: parent.right; text: App.t.levelAfter + " " + q.modelData.level; size: 11; color: Theme.secondary } }
            HoverHandler { id: qh; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: App.open("quest", q.modelData.id) }
        }
        footer: Column { width: lv.width - 12; topPadding: 12; spacing: 4; Txt { visible: !p.d.reached && lv.count > 0; text: App.t.levelPart; size: 12; color: Theme.orange } Txt { text: App.t.levelNote; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap } }
        Empty { visible: lv.count === 0; width: lv.width; y: 40; icon: "trending-up"; title: App.t.levelNone }
    }
}
