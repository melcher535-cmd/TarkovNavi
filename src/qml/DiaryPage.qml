import QtQuick
import QtQuick.Controls.Basic
import "."

Column {
    id: p
    readonly property var d: App.diary
    readonly property var st: d.stats || ({})
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    spacing: 16
    onVisibleChanged: if (visible) App.syncDiary()
    function hours(m) { return m >= 60 ? Math.floor(m / 60) + " h " + (m % 60) + " min" : m + " min" }
    component Stat: Rectangle {
        property string label
        property string value
        property string sub
        width: (p.width - 3 * 14) / 4; height: 92; radius: 20; color: p.card; border.width: 1; border.color: Theme.separator
        Column { x: 18; width: parent.width - 30; anchors.verticalCenter: parent.verticalCenter; spacing: 2
            Txt { text: parent.parent.label; size: 12; color: Theme.secondary }
            Txt { text: parent.parent.value; size: 24; weight: Font.Bold; width: parent.width; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 15 }
            Txt { text: parent.parent.sub; size: 11; color: Theme.tertiary; width: parent.width; elide: Text.ElideRight } }
    }
    Row {
        spacing: 14
        Stat { label: App.t.diaryRaids + " " + App.modeName; value: p.st.raids || p.d.count; sub: p.st.raids ? App.t.statLogged.replace("{}", p.d.count) : p.d.week + " " + App.t.diaryWeek }
        Stat { label: App.t.diaryTime; value: p.hours(p.d.minutes); sub: App.t.diaryLogged }
        Stat { label: App.t.diaryAvg; value: p.d.average + " min"; sub: App.t.diaryLogged }
        Stat { label: App.t.diaryRate; value: p.st.raids ? p.st.rate + " %" : p.d.rate < 0 ? "–" : p.d.rate + " %"; sub: p.st.raids ? p.st.ok + " · KIA " + p.st.dead + " · RT " + p.st.run : p.d.rate < 0 ? App.t.diaryMark : App.t.diaryOf.replace("{}", p.d.marked) }
    }
    Item {
        width: parent.width; height: 34
        Row { spacing: 12; anchors.verticalCenter: parent.verticalCenter
            Btn { id: sb; text: App.t.statBtn; icon: "scan-text"; onClicked: stats.toggle()
                StatsPop { id: stats; objectName: "stats"; y: parent.height + 8 } }
            Txt { visible: !!p.st.raids; anchors.verticalCenter: parent.verticalCenter; size: 12; color: Theme.secondary; text: App.t.statFrom.replace("{}", p.st.when || "") } }
        Btn { visible: App.dropped; anchors.right: parent.right; text: App.t.undrop; style: "plain"; onClicked: App.undropRaid() }
    }
    Empty { visible: p.d.count === 0; width: parent.width; topPadding: 50; icon: "notebook-pen"; title: App.t.diaryNone; sub: App.t.diaryNoneSub }
    Row {
        visible: p.d.count > 0; spacing: 16
        Rectangle {
            width: 330; height: mc.height + 36; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator
            Column {
                id: mc
                x: 18; y: 18; width: parent.width - 36; spacing: 13
                Repeater {
                    model: p.d.maps
                    Column {
                        id: m
                        required property var modelData
                        required property int index
                        width: mc.width; spacing: 6
                        Item { width: parent.width; height: 17; Txt { text: m.modelData.name; weight: Font.DemiBold } Txt { anchors.right: parent.right; text: m.modelData.count + " · Ø " + m.modelData.average + " min"; size: 12; color: Theme.secondary } }
                        Rectangle { width: parent.width; height: 6; radius: 3; color: Theme.fill
                            Rectangle { height: 6; radius: 3; color: Theme.accent; width: parent.width * m.modelData.f; transformOrigin: Item.Left
                                NumberAnimation on scale { from: 0; to: 1; duration: 500 + 60 * m.index; easing.type: Easing.OutCubic } } }
                    }
                }
                Txt { text: App.t.diarySub; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.2 }
            }
        }
        ListView {
            id: lv
            width: p.width - 346; height: 540; clip: true; spacing: 8; model: p.d.rows; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
            property real keep: 0
            onModelChanged: contentY = Math.min(keep, Math.max(0, contentHeight - height))
            onContentYChanged: if (moving) keep = contentY
            delegate: Rectangle {
                id: r
                required property var modelData
                width: lv.width - 12; height: 62; radius: 18; color: p.card; border.width: 1; border.color: Theme.separator
                HoverHandler { id: rh }
                Column {
                    anchors { left: parent.left; leftMargin: 18; right: mk.left; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 3
                    Txt { text: r.modelData.map + "  ·  " + r.modelData.minutes + " min" + (r.modelData.stops ? "  ·  " + r.modelData.stops + " " + (r.modelData.stops === 1 ? App.t.stop : App.t.stops) : ""); weight: Font.DemiBold; size: 14; width: parent.width; elide: Text.ElideRight }
                    Txt { text: r.modelData.when + (r.modelData.quests ? "  ·  " + r.modelData.quests : ""); size: 11; color: Theme.secondary; width: parent.width; elide: Text.ElideRight }
                }
                Row {
                    id: mk
                    anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } spacing: 6
                    Btn { opacity: rh.hovered ? 1 : 0; icon: "trash-2"; Accessible.name: App.t.drop; ToolTip.visible: dh.hovered; ToolTip.text: App.t.drop; ToolTip.delay: 400; HoverHandler { id: dh } onClicked: { lv.keep = lv.contentY; App.dropRaid(r.modelData.id) } }
                    Btn { visible: r.modelData.trail; icon: "play"; text: App.t.trailSee; size: 11; onClicked: App.replayRaid(r.modelData.id) }
                    Repeater {
                        model: [{ k: "ok", i: "check", c: Theme.green, t: App.t.survived }, { k: "run", i: "footprints", c: Theme.orange, t: App.t.runthrough }, { k: "dead", i: "skull", c: Theme.red, t: App.t.died }]
                        Btn { required property var modelData; icon: modelData.i; tint: modelData.c; active: r.modelData.result === modelData.k; Accessible.name: modelData.t
                            ToolTip.visible: th.hovered; ToolTip.text: modelData.t; ToolTip.delay: 400; HoverHandler { id: th }
                            onClicked: { lv.keep = lv.contentY; App.markRaid(r.modelData.id, modelData.k) } }
                    }
                }
            }
        }
    }
}
