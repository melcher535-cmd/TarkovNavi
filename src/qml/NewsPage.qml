import QtQuick
import QtQuick.Controls.Basic
import "."

ListView {
    id: lv
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    clip: true; spacing: 14; model: visible ? App.news : []; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
    onVisibleChanged: if (visible) seen.restart()
    Timer { id: seen; interval: 1500; onTriggered: App.seenNews() }
    delegate: Rectangle {
        id: d
        required property var modelData
        width: lv.width - 12; height: Math.max(a.height, b.height) + 58; radius: 22; color: lv.card; border.width: 1; border.color: Theme.separator
        Txt { x: 20; y: 16; text: d.modelData.when; size: 15; weight: Font.Bold }
        Column { id: a; x: 20; y: 44; width: d.modelData.prices.length ? parent.width * 0.52 - 30 : parent.width - 40; spacing: 5
            Repeater { model: d.modelData.quests; Item { id: q; required property var modelData; width: a.width; height: 24
                Tag { id: tg; anchors.verticalCenter: parent.verticalCenter; text: q.modelData.what; tint: q.modelData.fresh ? Theme.green : q.modelData.id ? Theme.accent : Theme.red }
                Txt { anchors { left: tg.right; leftMargin: 10; right: parent.right; verticalCenter: parent.verticalCenter } text: q.modelData.name; weight: Font.Medium; elide: Text.ElideRight }
                HoverHandler { enabled: !!q.modelData.id; cursorShape: Qt.PointingHandCursor } TapHandler { enabled: !!q.modelData.id; onTapped: App.open("quest", q.modelData.id) } } } }
        Column { id: b; visible: d.modelData.prices.length > 0; x: d.modelData.quests.length ? parent.width * 0.52 + 6 : 20; y: 40; width: parent.width - x - 20; spacing: 5
            Txt { text: App.t.newsPrices; size: 12; color: Theme.secondary; height: 20 }
            Repeater { model: d.modelData.prices; Item { id: r; required property var modelData; width: b.width; height: 22
                Txt { text: r.modelData.name; width: parent.width - 210; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter }
                Txt { anchors { right: parent.right; rightMargin: 68; verticalCenter: parent.verticalCenter } text: r.modelData.was + " → " + r.modelData.now; size: 11; color: Theme.secondary }
                Txt { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: r.modelData.pct; weight: Font.Bold; size: 12; color: r.modelData.up ? Theme.red : Theme.green } } } }
    }
    Empty { visible: lv.count === 0; width: Math.min(420, lv.width); anchors.horizontalCenter: parent.horizontalCenter; y: 60; icon: "newspaper"; title: App.t.newsNone; sub: App.t.newsNoneSub }
}
