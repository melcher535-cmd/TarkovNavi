import QtQuick
import QtQuick.Controls.Basic
import "."

Item {
    id: p
    property alias query: sf.text
    onVisibleChanged: if (visible) App.loadCheckIcons()
    Connections { target: App; enabled: p.visible; function onCheckChanged() { icons.restart() } }
    Timer { id: icons; interval: 250; onTriggered: App.loadCheckIcons() }
    SearchField { id: sf; width: parent.width; implicitHeight: 44; placeholder: App.t.checkHint; onTextChanged: App.setCheckQuery(text) }
    ListView {
        id: lv
        anchors { top: sf.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: parent.bottom; rightMargin: -12 }
        clip: true; spacing: 10; model: App.checkModel; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        delegate: Rectangle {
            id: d
            required property var row
            width: lv.width - 12; height: 80; radius: 20; color: Theme.dark ? "#29292d" : "#ffffff"; border.width: 1; border.color: Theme.separator
            Rectangle {
                id: ic
                x: 12; anchors.verticalCenter: parent.verticalCenter; width: 56; height: 56; radius: 14; color: Theme.dark ? "#3a3a40" : "#ececf1"
                Image { id: im; anchors.fill: parent; anchors.margins: 3; source: d.row.icon; asynchronous: true; fillMode: Image.PreserveAspectFit; mipmap: true }
                Icon { visible: im.status !== Image.Ready; anchors.centerIn: parent; name: "package"; color: Theme.tertiary; size: 22 }
            }
            Rectangle {
                id: badge
                x: 84; anchors.verticalCenter: parent.verticalCenter; width: 118; height: 34; radius: 17
                readonly property color c: d.row.keep ? Theme.orange : d.row.where ? Theme.green : Theme.tertiary
                color: Qt.rgba(c.r, c.g, c.b, 0.18)
                Row { anchors.centerIn: parent; spacing: 6; Icon { name: d.row.keep ? "lock-keyhole" : d.row.where ? "banknote" : "x"; color: badge.c; size: 15; anchors.verticalCenter: parent.verticalCenter } Txt { text: d.row.keep ? App.t.keep : d.row.where ? App.t.sell : "–"; color: badge.c; weight: Font.Bold } }
            }
            Column {
                anchors { left: badge.right; leftMargin: 16; right: pr.left; rightMargin: 14; verticalCenter: parent.verticalCenter } spacing: 3
                Txt { text: d.row.name; size: 14; weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight }
                Txt { visible: text; text: d.row.keep ? d.row.missing + "× " + (d.row.fir ? "(" + App.t.fir + ") " : "") + d.row.for : ""; size: 12; color: Theme.orange; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
            }
            Column {
                id: pr
                anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter } width: 210; spacing: 2
                Txt { text: d.row.where ? d.row.price : App.t.worthless; size: 17; weight: Font.Bold; anchors.right: parent.right }
                Txt { visible: text; text: d.row.where + (d.row.slot ? " · " + d.row.slot + " " + App.t.perSlot : ""); size: 11; weight: Font.DemiBold; color: Theme.accent; anchors.right: parent.right }
                Txt { visible: text; text: d.row.other; size: 11; color: Theme.secondary; anchors.right: parent.right }
            }
        }
        footer: Txt { visible: lv.count > 0; text: App.t.checkFee; size: 11; color: Theme.tertiary; topPadding: 12; bottomPadding: 12 }
    }
    Empty { visible: lv.count === 0; anchors.centerIn: lv; width: 320; icon: "banknote"; title: sf.text.length > 1 ? App.t.checkNone : App.t.checkHint; sub: App.t.checkHintSub }
}
