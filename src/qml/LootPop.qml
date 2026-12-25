import QtQuick
import "."

Popover {
    id: p
    property string kind: "all"
    property int mins: 20
    width: 340; padding: 16
    Column {
        width: parent.width; spacing: 12
        Row { spacing: 10; Rectangle { width: 34; height: 34; radius: 11; color: Theme.orange; Icon { anchors.centerIn: parent; name: "coins"; color: "#ffffff"; size: 19 } } Column { width: 260; Txt { text: App.t.lootRun; size: 16; weight: Font.Bold } Txt { text: App.t.lootRunSub; size: 11; color: Theme.secondary; width: parent.width; wrapMode: Text.WordWrap } } }
        Flow { width: parent.width; spacing: 6; Repeater { model: ["all", "money", "tech", "gear", "med", "keys"]; Btn { required property string modelData; text: App.t["k_" + modelData]; size: 12; implicitHeight: 28; active: p.kind === modelData; tint: Theme.orange; onClicked: p.kind = modelData } } }
        Segmented { width: parent.width; value: String(p.mins); onPicked: k => p.mins = Number(k); options: [10, 15, 20, 30].map(m => ({ key: String(m), text: m + " min" })) }
        Rectangle { visible: !!App.loot.on; width: parent.width; height: lc.height + 20; radius: 14; color: Theme.fill
            Column { id: lc; x: 12; y: 10; width: parent.width - 24; spacing: 3; Txt { text: "~" + App.loot.value + " · " + App.loot.stops + " " + App.t.stops; weight: Font.Bold; size: 15 } Txt { text: App.t.lootEst; size: 11; color: Theme.secondary } Txt { visible: !!App.loot.suggested; text: App.t.lootSpawn; size: 11; color: Theme.orange; width: parent.width; wrapMode: Text.WordWrap } } }
        Row { spacing: 8
            Btn { text: App.loot.busy ? "…" : App.t.lootGo; icon: "route"; style: "filled"; tint: Theme.orange; enabled: !App.loot.busy; onClicked: App.startLoot(p.kind, p.mins) }
            Btn { visible: !!App.loot.on; text: App.t.lootEnd; style: "plain"; tint: Theme.red; onClicked: { App.clearLoot(); p.close() } } }
    }
}
