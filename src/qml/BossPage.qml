import QtQuick
import QtQuick.Controls.Basic
import "."

GridView {
    id: g
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    clip: true; model: visible ? App.bosses : []; cellWidth: Math.floor((width - 12) / 2); cellHeight: 276; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
    delegate: Item {
        id: d
        required property var modelData
        width: g.cellWidth; height: g.cellHeight
        Rectangle {
            anchors { fill: parent; rightMargin: 14; bottomMargin: 14 } radius: 22; color: g.card; border.width: 1; border.color: Theme.separator
            Rectangle { x: 16; y: 16; width: 76; height: 76; radius: 18; color: Theme.dark ? "#3a3a40" : "#ececf1"; clip: true; Icon { visible: im.status !== Image.Ready; anchors.centerIn: parent; name: "skull"; size: 32; color: Theme.red } Image { id: im; anchors.fill: parent; source: d.modelData.pic; asynchronous: true; mipmap: true; fillMode: Image.PreserveAspectCrop } }
            Column { x: 108; y: 18; width: parent.width - 124; spacing: 4
                Txt { text: d.modelData.name; size: 19; weight: Font.Bold; width: parent.width; elide: Text.ElideRight }
                Txt { text: d.modelData.hp + " " + App.t.bossHp + " · " + App.t.shotChest + " " + d.modelData.chest + " · " + App.t.shotHead + " " + d.modelData.head; size: 12; color: Theme.secondary; width: parent.width; elide: Text.ElideRight }
                Row { spacing: 6; Tag { text: App.t.p_armor + " " + (d.modelData.armor || "–"); tint: d.modelData.armor > 4 ? Theme.red : Theme.orange } Tag { text: App.t.p_helmet + " " + (d.modelData.helmet || "–"); tint: d.modelData.helmet > 4 ? Theme.red : Theme.orange } } }
            Column { x: 16; y: 104; width: parent.width - 32; spacing: 5
                Repeater { model: d.modelData.maps.slice(0, 3); Item { id: mp; required property var modelData; width: parent.width; height: 18
                    Txt { text: mp.modelData.map; weight: Font.DemiBold; size: 12; width: 120; elide: Text.ElideRight } Txt { x: 124; text: mp.modelData.spots || App.t.bossSpot; size: 12; color: Theme.secondary; width: parent.width - 176; elide: Text.ElideRight } Txt { anchors.right: parent.right; text: mp.modelData.chance + " %"; weight: Font.Bold; size: 12; color: Theme.red }
                    HoverHandler { cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: App.selectMap(mp.modelData.id) } } } }
            Column { x: 16; anchors { bottom: parent.bottom; bottomMargin: 14 } width: parent.width - 32; spacing: 3
                Txt { visible: d.modelData.ammo.length > 0; text: App.t.bossAmmo; size: 11; color: Theme.tertiary }
                Txt { visible: d.modelData.ammo.length > 0; text: d.modelData.ammo.join(", "); size: 12; weight: Font.Medium; color: Theme.green; width: parent.width; elide: Text.ElideRight }
                Txt { visible: d.modelData.loot.length > 0; text: App.t.bossLoot + ": " + d.modelData.loot.map(l => l.short).join(", "); size: 12; color: Theme.secondary; width: parent.width; elide: Text.ElideRight } }
        }
    }
}
