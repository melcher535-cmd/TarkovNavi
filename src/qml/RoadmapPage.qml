import QtQuick
import QtQuick.Shapes
import QtQuick.Controls.Basic
import "."

Column {
    id: p
    readonly property var d: App.roadmapData
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    readonly property var tint: ({ active: Theme.orange, open: Theme.green, level: Theme.teal, locked: Theme.tertiary })
    spacing: 18

    // Kopf: Ziel, Rest, Suche
    Item {
        width: parent.width; height: 74; z: 5
        Rectangle { id: gi; width: 62; height: 62; radius: 19; color: Theme.orange; anchors.verticalCenter: parent.verticalCenter; Icon { anchors.centerIn: parent; name: p.d.goal === "kappa" ? "trophy" : "milestone"; color: "#ffffff"; size: 30 } }
        Column {
            anchors { left: gi.right; leftMargin: 16; right: tools.left; rightMargin: 16; verticalCenter: parent.verticalCenter } spacing: 3
            Txt { text: p.d.title; size: 24; weight: Font.Bold; width: parent.width; elide: Text.ElideRight }
            Txt { text: p.d.left ? p.d.left + " " + App.t.roadLeft + " " + p.d.title + (p.d.level > App.level ? " · " + App.t.roadLevel + " " + p.d.level : "") : App.t.roadDoneSub; color: Theme.secondary; width: parent.width; elide: Text.ElideRight }
        }
        Row {
            id: tools
            anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 10
            Btn { text: "Kappa"; icon: "trophy"; tint: Theme.orange; active: p.d.goal === "kappa"; implicitHeight: 34; onClicked: App.setGoal("kappa") }
            SearchField { id: sf; width: 250; placeholder: App.t.roadGoal; onTextChanged: hits.rows = App.findQuests(text) }
        }
        Rectangle {
            id: hits
            property var rows: []
            visible: rows.length > 0; width: 340; height: hc.height + 12; radius: 16; color: Theme.popover; border.width: 1; border.color: Theme.separator
            anchors { right: parent.right; top: tools.bottom; topMargin: 6 }
            Column { id: hc; x: 6; y: 6; width: parent.width - 12
                Repeater { model: hits.rows; MenuRow { required property var modelData; width: hc.width; icon: modelData.done ? "circle-check" : "milestone"; iconColor: modelData.done ? Theme.green : Theme.accent; text: modelData.name; sub: modelData.trader; onClicked: { App.setGoal(modelData.id); sf.text = "" } } } }
        }
    }

    // Beste nächste Quests
    Txt { visible: p.d.next.length > 0; text: App.t.roadNext; size: 15; weight: Font.DemiBold }
    Grid {
        id: ng
        visible: p.d.next.length > 0; width: parent.width; columns: 3; spacing: 12
        Repeater {
            model: p.d.next
            Rectangle {
                id: n
                required property var modelData
                required property int index
                width: (ng.width - 24) / 3; height: 78; radius: 20; color: p.card; border.width: 1; border.color: Theme.separator
                scale: nh.hovered ? 1.02 : 1
                Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                Rectangle { x: 14; width: 32; height: 32; radius: 16; anchors.verticalCenter: parent.verticalCenter; color: n.index === 0 ? Theme.orange : Theme.accent; Txt { anchors.centerIn: parent; text: n.index + 1; color: "#ffffff"; weight: Font.Bold; size: 14 } }
                Column {
                    anchors { left: parent.left; leftMargin: 58; right: nb.left; rightMargin: 8; verticalCenter: parent.verticalCenter } spacing: 2
                    Txt { text: n.modelData.name; weight: Font.DemiBold; size: 14; width: parent.width; elide: Text.ElideRight }
                    Txt { text: n.modelData.trader + (n.modelData.maps ? " · " + n.modelData.maps : ""); size: 11; color: Theme.secondary; width: parent.width; elide: Text.ElideRight }
                    Txt { visible: n.modelData.after > 0; text: "+" + n.modelData.after + " " + App.t.roadUnlocks; size: 11; weight: Font.DemiBold; color: Theme.green }
                }
                HoverHandler { id: nh; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: App.open("quest", n.modelData.id) }
                Btn { id: nb; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } icon: n.modelData.selected ? "check" : "route"; active: n.modelData.selected; Accessible.name: App.t.addRoute; onClicked: App.toggleQuest(n.modelData.id) }
            }
        }
    }

    // Baum
    Txt { visible: p.d.left > 0; text: App.t.roadTree; size: 15; weight: Font.DemiBold }
    Rectangle {
        visible: p.d.left > 0; width: parent.width; height: Math.min(560, p.d.height + 56); radius: 24; color: p.card; border.width: 1; border.color: Theme.separator; clip: true
        Flickable {
            id: fl
            anchors.fill: parent; anchors.margins: 14; clip: true; boundsBehavior: Flickable.StopAtBounds
            contentWidth: Math.max(width, p.d.width + 28); contentHeight: Math.max(height, p.d.height + 24)
            ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AsNeeded }
            ScrollBar.vertical: Bar {}
            Item {
                id: tree
                x: 14; y: Math.max(12, (fl.height - p.d.height) / 2)
                property real grow: 0
                Connections { target: App; function onShowRoadmap() { ga.restart() } }
                Component.onCompleted: ga.restart()
                NumberAnimation { id: ga; target: tree; property: "grow"; from: 0; to: 1; duration: 700; easing.type: Easing.OutCubic }
                Shape {
                    preferredRendererType: Shape.CurveRenderer; opacity: tree.grow
                    ShapePath {
                        strokeColor: Theme.dark ? "#4d4d55" : "#c9c9d2"; strokeWidth: 2; fillColor: "transparent"
                        PathSvg { path: p.d.lines.map(l => { const m = (l.x1 + l.x2) / 2; return `M ${l.x1} ${l.y1} C ${m} ${l.y1} ${m} ${l.y2} ${l.x2} ${l.y2}` }).join(" ") || "M 0 0" }
                    }
                }
                Repeater {
                    model: p.d.nodes
                    Rectangle {
                        id: q
                        required property var modelData
                        readonly property real e: Math.max(0, Math.min(1, tree.grow * 2 - modelData.x / Math.max(1, p.d.width)))
                        x: modelData.x; y: modelData.y + (1 - e) * 16; opacity: e; readonly property bool flag: modelData.goal && modelData.after === 0
                        width: 212; height: 62; radius: 16; color: qh.hovered ? (Theme.dark ? "#414148" : "#e9e9ef") : Theme.dark ? "#343439" : "#f4f4f8"
                        border.width: modelData.state === "locked" ? 0 : 1.6; border.color: p.tint[modelData.state]
                        Rectangle { x: 12; width: 9; height: 9; radius: 5; color: q.modelData.color; y: 14 }
                        Column {
                            anchors { left: parent.left; leftMargin: 30; right: parent.right; rightMargin: q.flag ? 28 : 12; verticalCenter: parent.verticalCenter } spacing: 3
                            Txt { text: q.modelData.name; weight: Font.DemiBold; color: q.modelData.state === "locked" ? (Theme.dark ? "#c4c4ca" : "#55555b") : Theme.label; size: 12; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                            Txt {
                                text: q.modelData.state === "active" ? App.t.active : q.modelData.state === "open" ? App.t.available : q.modelData.state === "level" ? App.t.fromLevel + " " + q.modelData.level : q.modelData.trader
                                size: 11; weight: Font.Medium; color: q.modelData.state === "locked" ? Theme.secondary : p.tint[q.modelData.state]; width: parent.width; elide: Text.ElideRight
                            }
                        }
                        Icon { visible: q.flag; name: "flag"; color: Theme.orange; size: 13; anchors { right: parent.right; top: parent.top; margins: 9 } }
                        HoverHandler { id: qh; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: App.open("quest", q.modelData.id) }
                    }
                }
            }
        }
    }
    Empty { visible: p.d.left === 0; width: parent.width; icon: "trophy"; title: App.t.roadDone; sub: App.t.roadDoneSub }

    // Story
    Txt { visible: App.storyNext.length > 0; text: App.t.roadStory; size: 15; weight: Font.DemiBold; topPadding: 6 }
    Grid {
        id: sg
        width: parent.width; columns: 2; spacing: 12
        Repeater {
            model: App.storyNext
            Rectangle {
                id: s
                required property var modelData
                width: (sg.width - 12) / 2; height: 84; radius: 20; color: sh.hovered ? Theme.popover : p.card; border.width: 1; border.color: Theme.separator
                Rectangle { x: 14; y: 14; width: 4; height: parent.height - 28; radius: 2; color: Theme.fillHover
                    Rectangle { width: 4; radius: 2; color: Theme.purple; height: parent.height * s.modelData.done / Math.max(1, s.modelData.total); anchors.bottom: parent.bottom } }
                Column {
                    anchors { left: parent.left; leftMargin: 32; right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } spacing: 3
                    Txt { text: s.modelData.chapter + "  " + s.modelData.done + "/" + s.modelData.total; size: 11; weight: Font.DemiBold; color: Theme.purple; width: parent.width; elide: Text.ElideRight }
                    Txt { text: s.modelData.text; weight: Font.Medium; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                    Txt { visible: text; text: s.modelData.maps; size: 11; color: Theme.secondary; width: parent.width; elide: Text.ElideRight }
                }
                HoverHandler { id: sh; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: App.open("story", s.modelData.id) }
            }
        }
    }
}
