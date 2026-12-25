import QtQuick
import QtQuick.Controls.Basic
import "."

Flickable {
    id: f
    readonly property var m: App.mapInfo
    clip: true; contentHeight: col.height + 20; boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: Bar {}

    component Head: Txt { size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 6; topPadding: 14; bottomPadding: 6 }
    component Card: Rectangle { default property alias c: cc.data; width: col.width; height: cc.height + 20; radius: 16; color: Theme.card; Column { id: cc; x: 14; y: 10; width: parent.width - 28; spacing: 8 } }

    Column {
        id: col
        width: f.width
        Row {
            width: parent.width; spacing: 10
            Repeater {
                model: [{ i: "clock", v: f.m.duration + " " + App.t.minutes, l: App.t.raid }, { i: "users", v: f.m.players || "–", l: App.t.players }]
                Rectangle {
                    required property var modelData
                    width: (col.width - 10) / 2; height: 62; radius: 16; color: Theme.card
                    Icon { x: 14; name: parent.modelData.i; color: Theme.accent; size: 20; anchors.verticalCenter: parent.verticalCenter }
                    Column { x: 46; anchors.verticalCenter: parent.verticalCenter; Txt { text: parent.parent.modelData.v; size: 15; weight: Font.DemiBold } Txt { text: parent.parent.modelData.l; size: 11; color: Theme.secondary } }
                }
            }
        }
        Head { visible: (f.m.access || []).length > 0; text: App.t.access }
        Card {
            visible: (f.m.access || []).length > 0
            Repeater { model: f.m.access || []; Row { required property string modelData; spacing: 10; Icon { name: "key-round"; color: Theme.orange; size: 15 } Txt { text: parent.modelData; width: col.width - 60; wrapMode: Text.WordWrap; weight: Font.Medium } } }
        }
        Head { visible: (f.m.bosses || []).length > 0; text: App.t.bosses }
        Card {
            visible: (f.m.bosses || []).length > 0
            Repeater {
                model: f.m.bosses || []
                Item {
                    required property var modelData
                    width: col.width - 28; height: 20
                    Icon { name: "skull"; color: Theme.red; size: 15; anchors.verticalCenter: parent.verticalCenter }
                    Txt { x: 25; text: parent.modelData.name; weight: Font.Medium; anchors.verticalCenter: parent.verticalCenter }
                    Txt { text: parent.modelData.chance + " %"; color: Theme.secondary; anchors { right: parent.right; verticalCenter: parent.verticalCenter } }
                }
            }
        }
        Head { text: App.t.extracts }
        Card {
            Repeater {
                model: App.extracts
                Item {
                    id: e
                    required property var modelData
                    width: col.width - 28; height: ec.height + 2
                    Icon { y: 1; name: "log-out"; color: Theme.green; size: 15 }
                    Column { id: ec; x: 25; width: parent.width - 25; Txt { text: e.modelData.name; weight: Font.Medium; width: parent.width; elide: Text.ElideRight } Txt { visible: text; text: e.modelData.note; size: 11; color: Theme.secondary; width: parent.width; wrapMode: Text.WordWrap } }
                }
            }
            Repeater { model: f.m.unplaced || []; Column { required property string modelData; Txt { text: parent.modelData; weight: Font.Medium } Txt { text: App.t.unplaced; size: 11; color: Theme.secondary } } }
        }
        Head { visible: !!f.m.notes; text: App.t.notes }
        Card { visible: !!f.m.notes; Txt { text: f.m.notes || ""; width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.25; size: 12 } }
        Item { width: 1; height: 12 }
        Btn { text: App.t.openWiki; icon: "external-link"; onClicked: App.openUrl(f.m.wiki) }
    }
}
