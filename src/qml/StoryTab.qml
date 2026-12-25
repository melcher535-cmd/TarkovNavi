import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Shapes
import "."

Item {
    id: s
    readonly property bool inChapter: App.chapter.id !== undefined

    component Ring: Item {
        property real value: 0
        width: 32; height: 32
        Shape {
            anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeWidth: 3.5; strokeColor: Theme.fillHover; fillColor: "transparent"; PathAngleArc { centerX: 16; centerY: 16; radiusX: 14; radiusY: 14; startAngle: 0; sweepAngle: 360 } }
            ShapePath { strokeWidth: value > 0 ? 3.5 : -1; strokeColor: value >= 1 ? Theme.green : Theme.purple; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: 16; centerY: 16; radiusX: 14; radiusY: 14; startAngle: -90; sweepAngle: 360 * value } }
        }
        Icon { visible: value >= 1; anchors.centerIn: parent; name: "check"; color: Theme.green; size: 14 }
    }

    // ---------- Kapitelliste ----------
    Flickable {
        anchors.fill: parent; anchors.rightMargin: -10; visible: !s.inChapter; clip: true
        contentHeight: chapters.height + 10; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        Column {
            id: chapters
            width: parent.width - 10; spacing: 6
            Repeater {
                model: [true, false]
                Column {
                    id: grp
                    required property bool modelData
                    readonly property var items: App.chapters.filter(c => c.main === modelData)
                    width: chapters.width; visible: items.length > 0
                    Txt { text: grp.modelData ? App.t.mainStory : App.t.sideStory; size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 6; bottomPadding: 7; topPadding: grp.modelData ? 2 : 12 }
                    Rectangle {
                        width: parent.width; height: rows.height; radius: 16; color: Theme.card
                        Column {
                            id: rows
                            width: parent.width
                            Repeater {
                                model: grp.items
                                Item {
                                    id: r
                                    required property var modelData
                                    required property int index
                                    width: rows.width; height: 58
                                    Rectangle { anchors.fill: parent; anchors.margins: 3; radius: 13; color: rh.hovered ? Theme.fill : "transparent" }
                                    Ring { id: ring; x: 13; anchors.verticalCenter: parent.verticalCenter; value: r.modelData.total ? r.modelData.done / r.modelData.total : 0 }
                                    Column {
                                        anchors { left: ring.right; leftMargin: 12; right: chev.left; rightMargin: 8; verticalCenter: parent.verticalCenter } spacing: 2
                                        Txt { text: r.modelData.title; size: 14; weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight }
                                        Txt { text: r.modelData.done + " " + App.t.of + " " + r.modelData.total + (r.modelData.here ? " · " + r.modelData.here + "× " + App.mapName : ""); size: 11; color: r.modelData.here ? Theme.purple : Theme.secondary; width: parent.width; elide: Text.ElideRight }
                                    }
                                    Icon { id: chev; name: "chevron-right"; size: 15; color: Theme.tertiary; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } }
                                    Rectangle { visible: r.index > 0; x: 57; width: parent.width - 57; height: 1; color: Theme.separator }
                                    HoverHandler { id: rh; cursorShape: Qt.PointingHandCursor }
                                    TapHandler { onTapped: App.openChapter(r.modelData.id) }
                                }
                            }
                        }
                    }
                }
            }
            Txt { visible: App.chapters.length > 0 && text; text: App.t.storyEnglish; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap; leftPadding: 6; topPadding: 8 }
        }
        Empty { visible: App.chapters.length === 0; width: parent.width - 60; x: 30; y: 120; icon: "book-open"; title: App.t.noStory; sub: App.t.noStorySub }
    }

    // ---------- Kapitel ----------
    Item {
        anchors.fill: parent; visible: s.inChapter
        Item {
            id: ch
            width: parent.width; height: 34
            Btn { id: cb; icon: "chevron-left"; style: "plain"; implicitHeight: 30; onClicked: App.openChapter("") }
            Txt { anchors { left: cb.right; leftMargin: 4; right: only.left; rightMargin: 8; verticalCenter: cb.verticalCenter } text: App.chapter.title || ""; size: 17; weight: Font.Bold; elide: Text.ElideRight }
            Btn { id: only; anchors.right: parent.right; icon: "map"; text: App.t.onThisMap; size: 12; implicitHeight: 28; active: App.storyMapOnly; onClicked: App.toggleStoryMapOnly() }
        }
        Column {
            id: top
            y: 42; width: parent.width; spacing: 10
            Rectangle {
                width: parent.width; height: 42; radius: 14; color: sh.hovered ? Theme.fillHover : Theme.card
                Icon { x: 13; name: "flag"; color: Theme.purple; anchors.verticalCenter: parent.verticalCenter }
                Txt { x: 40; text: App.t.howToStart; weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
                Icon { name: "chevron-right"; size: 15; color: Theme.tertiary; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } }
                HoverHandler { id: sh; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: App.open("start", App.chapter.id) }
            }
            Column {
                visible: App.chapter.hasEndings === true; width: parent.width; spacing: 6
                Txt { text: App.t.ending; size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 6 }
                Segmented { width: parent.width; value: App.ending; onPicked: k => App.setEnding(k); options: App.endings.map(e => ({ key: e, text: e })) }
            }
        }
        ListView {
            id: list
            anchors { top: top.bottom; topMargin: 8; left: parent.left; right: parent.right; rightMargin: -10; bottom: parent.bottom; bottomMargin: plan.visible ? 48 : 0 }
            clip: true; model: App.storyModel; boundsBehavior: Flickable.StopAtBounds; cacheBuffer: 600
            ScrollBar.vertical: Bar {}
            delegate: Item {
                id: o
                required property var row
                width: list.width - 10; height: body.height + (hd.visible ? hd.height : 0)
                Txt { id: hd; visible: o.row.head; text: o.row.head; width: parent.width; wrapMode: Text.WordWrap; size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 6; rightPadding: 6; topPadding: 14; bottomPadding: 6 }
                Item {
                    id: body
                    y: hd.visible ? hd.height : 0; width: parent.width; height: Math.max(42, tx.height + 16)
                    Rectangle { anchors.fill: parent; anchors.bottomMargin: 2; radius: 13; color: App.detail.id === o.row.id ? Theme.fillHover : oh.hovered ? Theme.fill : "transparent" }
                    HoverHandler { id: oh; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: App.open("story", o.row.id) }
                    Check { id: ck; x: 2 + o.row.depth * 18; y: 4; size: o.row.optional ? 18 : 22; tint: Theme.green; checked: o.row.done; onToggled: App.toggleStoryDone(o.row.id) }
                    Column {
                        id: tx
                        y: 9; anchors { left: parent.left; leftMargin: 40 + o.row.depth * 18; right: rt.visible ? rt.left : parent.right; rightMargin: 8 } spacing: 4
                        Txt { text: o.row.text; width: parent.width; wrapMode: Text.WordWrap; size: o.row.optional ? 12 : 13; weight: o.row.optional ? Font.Normal : Font.Medium; color: o.row.done ? Theme.tertiary : o.row.optional ? Theme.secondary : Theme.label; font.strikeout: o.row.done }
                        Flow {
                            visible: o.row.maps.length > 0; width: parent.width; spacing: 5
                            Repeater { model: o.row.maps; Tag { required property string modelData; text: modelData; tint: modelData === App.mapName ? Theme.purple : Theme.secondary } }
                        }
                    }
                    Btn { id: rt; visible: o.row.here && !o.row.done; anchors { right: parent.right; rightMargin: 6 } y: 6; implicitHeight: 28; icon: o.row.inRoute ? "check" : "route"; size: 12; active: o.row.inRoute; tint: Theme.purple; Accessible.name: App.t.addRoute; onClicked: App.toggleStoryRoute(o.row.id) }
                }
            }
            Empty { visible: list.count === 0; width: parent.width - 60; anchors.centerIn: parent; icon: "map"; title: App.mapName; sub: App.t.nothingHere }
        }
        Btn { id: plan; visible: App.storyRouteCount > 0; text: App.t.plan + "  " + App.storyRouteCount; icon: "route"; style: "filled"; tint: Theme.purple; implicitHeight: 38; anchors { right: parent.right; bottom: parent.bottom } onClicked: App.planRoute() }
    }
}
