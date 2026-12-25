import QtQuick
import QtQuick.Controls.Basic
import "."

Item {
    id: i
    readonly property var d: App.detail
    readonly property bool story: d.kind === "story"
    readonly property bool action: d.kind === "quest" || story
    property string big: ""

    Flickable {
        anchors.fill: parent; anchors.margins: 18; anchors.rightMargin: 8; clip: true
        contentHeight: col.height + 10; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        Column {
            id: col
            width: parent.width - 10; spacing: 12
            Column {
                width: parent.width; spacing: 5
                Txt { text: i.d.title || ""; size: 19; weight: Font.Bold; width: parent.width - 40; wrapMode: Text.WordWrap }
                Txt { text: i.d.sub || ""; color: Theme.secondary; width: parent.width - 40; wrapMode: Text.WordWrap }
            }
            Row {
                visible: i.action; spacing: 8
                Btn { visible: !i.d.done; style: i.d.selected ? "gray" : "filled"; tint: i.story ? Theme.purple : Theme.accent; icon: i.d.selected ? "check" : "route"; text: i.d.selected ? App.t.inRoute : App.t.addRoute; onClicked: i.story ? App.toggleStoryRoute(i.d.id) : App.toggleQuest(i.d.id) }
                Btn { icon: "circle-check"; active: i.d.done === true; tint: Theme.green; text: i.d.done ? App.t.isDone : App.t.markDone; onClicked: i.story ? App.toggleStoryDone(i.d.id) : App.toggleQuestDone(i.d.id) }
            }
            Btn { visible: i.d.kind === "quest" && !i.d.done && !(App.route.steps || []).length; icon: "milestone"; text: App.t.roadHere; onClicked: App.setGoal(i.d.id) }
            Txt { visible: (i.d.requires || []).length > 0; text: App.t.requires + ": " + (i.d.requires || []).join(", "); width: parent.width; wrapMode: Text.WordWrap; size: 12; color: Theme.secondary }

            Column {
                visible: (i.d.objectives || []).length > 0; width: parent.width; spacing: 6
                Txt { visible: !i.story; text: App.t.objectives; size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 4 }
                Rectangle {
                    width: parent.width; height: oc.height + 8; radius: 16; color: Theme.card
                    Column {
                        id: oc
                        y: 4; width: parent.width
                        Repeater {
                            model: i.d.objectives || []
                            Item {
                                id: o
                                required property var modelData
                                width: oc.width; height: ot.height + 18
                                Icon { x: 12; y: 10; name: "map-pin"; size: 15; color: o.modelData.placed ? (i.story ? Theme.purple : Theme.accent) : Theme.tertiary }
                                Column {
                                    id: ot
                                    y: 9; anchors { left: parent.left; leftMargin: 36; right: parent.right; rightMargin: 12 } spacing: 5
                                    Txt { visible: !i.story; text: o.modelData.text; width: parent.width; wrapMode: Text.WordWrap; weight: o.modelData.here ? Font.Medium : Font.Normal; color: o.modelData.here || !o.modelData.maps.length ? Theme.label : Theme.secondary }
                                    Txt { text: [o.modelData.optional ? App.t.optional : "", o.modelData.maps.length ? o.modelData.maps.join(", ") : App.t.everyMap].filter(x => x).join(" · "); size: 11; color: Theme.secondary; width: parent.width; wrapMode: Text.WordWrap }
                                    Txt { visible: text; text: (o.modelData.time || []).length ? App.windowText(o.modelData.time, App.clock.a) : ""; size: 11; weight: Font.DemiBold; color: Theme.orange; width: parent.width; wrapMode: Text.WordWrap }
                                    Row {
                                        visible: App.mapId !== ""; spacing: 14
                                        Btn { visible: o.modelData.placed; text: App.t.map; style: "plain"; size: 12; implicitHeight: 20; onClicked: App.focusOn(o.modelData.x, o.modelData.y) }
                                        Btn { visible: o.modelData.here || i.story; text: o.modelData.placed ? App.t.movePlace : App.t.setPlace; style: "plain"; size: 12; implicitHeight: 20; onClicked: App.startPin(o.modelData.id) }
                                        Btn { visible: o.modelData.pinned; icon: "trash-2"; style: "plain"; tint: Theme.red; size: 11; implicitHeight: 20; Accessible.name: App.t.removePlace; onClicked: App.removePin(o.modelData.id) }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Repeater {
                model: [{ t: App.t.keys, i: "key-round", c: Theme.orange, r: (i.d.keys || []).map(k => ({ n: k.name, s: k.map })) },
                        { t: App.t.handIn + " / " + App.t.bring, i: "package", c: Theme.green, r: (i.d.items || []).map(k => ({ n: (k.count > 1 ? k.count + "× " : "") + k.name, s: k.fir ? App.t.fir : "" })) }]
                Column {
                    id: grp
                    required property var modelData
                    visible: modelData.r.length > 0; width: col.width; spacing: 6
                    Txt { text: grp.modelData.t; size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 4 }
                    Rectangle {
                        width: parent.width; height: ic.height + 20; radius: 16; color: Theme.card
                        Column {
                            id: ic
                            x: 12; y: 10; width: parent.width - 24; spacing: 9
                            Repeater { model: grp.modelData.r; Row { required property var modelData; spacing: 9; Icon { name: grp.modelData.i; color: grp.modelData.c; size: 15 } Column { width: ic.width - 24; Txt { text: parent.parent.modelData.n; width: parent.width; wrapMode: Text.WordWrap; weight: Font.Medium } Txt { visible: text; text: parent.parent.modelData.s; size: 11; color: Theme.secondary } } } }
                        }
                    }
                }
            }

            Column {
                visible: !!i.d.text; width: parent.width; spacing: 6
                Txt { text: App.t.guide; size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 4 }
                Rectangle { width: parent.width; height: gt.height + 24; radius: 16; color: Theme.card; Txt { id: gt; x: 14; y: 12; width: parent.width - 28; text: i.d.text || ""; wrapMode: Text.WordWrap; lineHeight: 1.28 } }
            }

            Column {
                visible: !!i.d.imageState; width: parent.width; spacing: 8
                Txt { text: App.t.pictures; size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 4 }
                Repeater {
                    model: i.d.images || []
                    Column {
                        id: pic
                        required property var modelData
                        width: col.width; spacing: 5
                        Rectangle {
                            width: parent.width; height: im.status === Image.Ready ? width * im.implicitHeight / Math.max(1, im.implicitWidth) : 180; radius: 12; color: Theme.fill; clip: true
                            Image { id: im; anchors.fill: parent; source: pic.modelData.url; asynchronous: true; fillMode: Image.PreserveAspectFit; mipmap: true }
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                            TapHandler { onTapped: { i.big = pic.modelData.url; viewer.open() } }
                        }
                        Txt { visible: text; text: pic.modelData.caption; size: 11; color: Theme.secondary; width: parent.width; wrapMode: Text.WordWrap; leftPadding: 4 }
                    }
                }
                Txt { visible: i.d.imageState === "loading"; text: "…"; size: 18; color: Theme.secondary; anchors.horizontalCenter: parent.horizontalCenter }
                Txt { visible: i.d.imageState === "wiki"; text: App.t.picWiki; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap; leftPadding: 4 }
                Rectangle {
                    visible: i.d.imageState === "blocked" || i.d.imageState === "none"; width: parent.width; height: bl.height + 28; radius: 16; color: Theme.card
                    Empty { id: bl; anchors.centerIn: parent; width: parent.width - 40; icon: "image-off"; title: i.d.imageState === "none" ? App.t.picNone : App.t.picFail; sub: i.d.imageState === "none" ? "" : App.t.picBlocked }
                }
            }
            Btn { visible: !!i.d.wiki; text: App.t.openWiki; icon: "external-link"; onClicked: App.openUrl(i.d.wiki) }
        }
    }
    Btn { icon: "x"; implicitHeight: 30; anchors { right: parent.right; top: parent.top; margins: 14 } Accessible.name: App.t.cancel; onClicked: App.closeDetail() }

    Popup {
        id: viewer
        parent: Overlay.overlay; anchors.centerIn: parent; width: parent.width - 80; height: parent.height - 80; modal: true; padding: 0
        background: Item {}
        Overlay.modal: Rectangle { color: "#d0000000" }
        Image { anchors.fill: parent; source: i.big; fillMode: Image.PreserveAspectFit; mipmap: true; asynchronous: true }
        TapHandler { onTapped: viewer.close() }
    }
}
