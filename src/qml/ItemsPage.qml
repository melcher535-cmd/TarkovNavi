import QtQuick
import QtQuick.Controls.Basic
import "."

Item {
    id: p
    onVisibleChanged: if (visible) App.loadIcons()
    Connections { target: App; enabled: p.visible; function onItemsChanged() { App.loadIcons() } }
    property bool checking: false
    Row {
        id: bar
        width: parent.width; spacing: 10
        SearchField { width: 260; visible: !p.checking; placeholder: App.t.itemSearch; onTextChanged: App.setItemQuery(text) }
        Segmented { width: 230; value: p.checking ? "check" : App.itemsAll ? "all" : "now"; onPicked: k => { p.checking = k === "check"; if (!p.checking) App.setItemsAll(k === "all") } options: [{ key: "now", text: App.t.itemsNow }, { key: "all", text: App.t.itemsAll }, { key: "check", text: App.t.itemsCheck }] }
        Btn { visible: !p.checking; text: App.t.firOnly; active: App.itemsFir; onClicked: App.toggleItemsFir() }
    }
    CheckPage { visible: p.checking; anchors { top: bar.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: parent.bottom } }
    Txt { visible: !p.checking; anchors { right: parent.right; verticalCenter: bar.verticalCenter } text: App.itemValue + "  " + App.t.worth; color: Theme.secondary; size: 12 }
    GridView {
        id: g
        visible: !p.checking
        anchors { top: bar.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: parent.bottom; rightMargin: -12 }
        clip: true; model: App.itemModel; boundsBehavior: Flickable.StopAtBounds; cacheBuffer: 600
        cellWidth: Math.floor((width - 12) / Math.max(1, Math.floor(width / 350))); cellHeight: 92
        ScrollBar.vertical: Bar {}
        delegate: Item {
            id: d
            required property var row
            width: g.cellWidth; height: g.cellHeight
            Rectangle {
                anchors { fill: parent; rightMargin: 12; bottomMargin: 12 } radius: 18; color: Theme.dark ? "#29292d" : "#ffffff"; border.width: 1; border.color: d.row.ok ? Theme.green : Theme.separator
                opacity: d.row.ok ? 0.65 : 1
                Behavior on opacity { NumberAnimation { duration: Theme.smooth } }
                Rectangle {
                    id: ic
                    x: 10; anchors.verticalCenter: parent.verticalCenter; width: 58; height: 58; radius: 13; color: Theme.dark ? "#3a3a40" : "#ececf1"
                    Image { id: im; anchors.fill: parent; anchors.margins: 3; source: d.row.icon; asynchronous: true; fillMode: Image.PreserveAspectFit; mipmap: true }
                    Icon { visible: im.status !== Image.Ready; anchors.centerIn: parent; name: "package"; color: Theme.tertiary; size: 22 }
                }
                Column {
                    anchors { left: ic.right; leftMargin: 11; right: st.left; rightMargin: 8; verticalCenter: parent.verticalCenter } spacing: 2
                    Txt { text: d.row.name; weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight }
                    Txt { text: d.row.price + (d.row.price !== d.row.slot ? " · " + d.row.slot + " " + App.t.perSlot : ""); size: 11; color: Theme.secondary; width: parent.width; elide: Text.ElideRight }
                    Txt { text: d.row.for; size: 11; color: Theme.tertiary; width: parent.width; elide: Text.ElideRight }
                }
                Column {
                    id: st
                    anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } spacing: 3
                    Stepper { value: d.row.have; to: 9999; suffix: "/" + d.row.need; onMoved: v => App.addItem(d.row.id, v - d.row.have) }
                    Txt { visible: d.row.fir > 0; anchors.horizontalCenter: parent.horizontalCenter; text: (d.row.fir < d.row.need ? d.row.fir + "× " : "") + "FIR"; size: 10; weight: Font.Bold; color: Theme.orange }
                }
            }
        }
        Empty { visible: g.count === 0; anchors.centerIn: parent; width: 300; icon: "package"; title: App.t.noItems; sub: App.t.noItemsSub }
    }
}
