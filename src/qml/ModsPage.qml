import QtQuick
import QtQuick.Controls.Basic
import "."

// SPT-Mods: installierte Versionen, Updates laden und zurücknehmen.
Item {
    id: p
    readonly property var d: App.modInfo
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    onVisibleChanged: if (visible) App.scanMods()
    Rectangle {
        id: hd
        width: parent.width; height: 100; radius: 24; border.width: 1; border.color: Theme.separator
        gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Theme.dark ? "#33244a" : "#f0e4ff" } GradientStop { position: 1; color: Theme.dark ? "#1f3350" : "#dcebff" } }
        Rectangle { x: 24; anchors.verticalCenter: parent.verticalCenter; width: 48; height: 48; radius: 15; color: Theme.purple; Icon { anchors.centerIn: parent; name: "puzzle"; color: "#ffffff"; size: 25 } }
        Column { x: 88; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 470; spacing: 4
            Txt { text: p.d.busy === "scan" ? App.t.modScan : p.d.busy === "check" ? App.t.modAsk : p.d.busy === "install" ? App.t.modInstalling : App.mods.length + " " + App.t.modCount; size: 20; weight: Font.Bold; width: parent.width; elide: Text.ElideRight }
            Txt { text: p.d.error || ((p.d.spt ? "SPT " + p.d.spt : "") + (p.d.checked ? " · " + App.t.modFresh + " " + p.d.checked : "")); size: 12; color: p.d.error ? Theme.red : Theme.secondary; width: parent.width; wrapMode: Text.WordWrap }
            Rectangle { visible: p.d.busy === "install"; width: 260; height: 5; radius: 3; color: Theme.fillHover; Rectangle { height: 5; radius: 3; color: Theme.purple; width: parent.width * p.d.progress; Behavior on width { NumberAnimation { duration: 200 } } } } }
        Row { anchors { right: parent.right; rightMargin: 24; verticalCenter: parent.verticalCenter } spacing: 10
            Btn { text: p.d.wait > 0 && !p.d.busy ? App.t.modWait.replace("{}", p.d.wait) : App.t.modCheck; icon: "refresh-cw"; enabled: !p.d.busy && p.d.wait <= 0 && p.d.found; anchors.verticalCenter: parent.verticalCenter; onClicked: App.checkMods() }
            Btn { visible: p.d.updates > 0; text: App.t.modAll + "  " + p.d.updates; icon: "download"; style: "filled"; tint: Theme.purple; implicitHeight: 38; enabled: !p.d.busy; onClicked: App.updateAllMods() } }
    }
    ListView {
        id: lv
        y: 114; width: parent.width + 12; height: parent.height - 114; clip: true; spacing: 8; model: App.mods; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        delegate: Rectangle {
            id: m
            required property var modelData
            readonly property color tint: ({ current: Theme.green, update: Theme.purple, blocked: Theme.orange, old: Theme.red })[modelData.state] || Theme.secondary
            width: lv.width - 12; height: 66; radius: 18; color: p.card; border.width: modelData.state === "update" ? 2 : 1; border.color: modelData.state === "update" ? Theme.purple : Theme.separator
            Column { x: 20; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 420; spacing: 3
                Row { spacing: 8; Txt { text: m.modelData.name; size: 15; weight: Font.DemiBold } Tag { visible: m.modelData.client; text: "Client"; tint: Theme.accent; anchors.verticalCenter: parent.verticalCenter } Tag { visible: m.modelData.server; text: "Server"; tint: Theme.teal; anchors.verticalCenter: parent.verticalCenter } }
                Txt { text: m.modelData.why ? (m.modelData.state === "blocked" ? App.t.modBlockedBy + " " : "") + m.modelData.why : m.modelData.guid; size: 11; color: Theme.secondary; width: parent.width; elide: Text.ElideRight } }
            Row { anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter } spacing: 14
                Txt { text: m.modelData.version + (m.modelData.new ? "  →  " + m.modelData.new : ""); weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter; font.features: { "tnum": 1 } }
                Tag { visible: !!m.modelData.state && m.modelData.state !== "update"; text: App.t["ms_" + (m.modelData.state || "unknown")]; tint: m.tint; anchors.verticalCenter: parent.verticalCenter }
                Btn { visible: m.modelData.state === "update"; text: App.t.modGet + (m.modelData.size ? " · " + m.modelData.size : ""); icon: "download"; size: 12; enabled: !p.d.busy; onClicked: App.updateMod(m.modelData.guid) } }
        }
        footer: Column { width: lv.width - 12; topPadding: 12; spacing: 8
            Txt { visible: lv.count > 0; text: App.t.modNote; size: 12; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap }
            Txt { visible: p.d.backups.length > 0; text: App.t.modBackups; weight: Font.DemiBold; topPadding: 6 }
            Repeater { model: p.d.backups; Item { id: b; required property var modelData; width: parent.width; height: 34; Txt { anchors.verticalCenter: parent.verticalCenter; text: b.modelData.name + " " + b.modelData.version + "  ·  " + b.modelData.when; color: Theme.secondary } Btn { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: App.t.modUndo; icon: "undo-2"; size: 12; implicitHeight: 28; enabled: !p.d.busy; onClicked: App.undoMod(b.modelData.path) } } } }
        Empty { visible: lv.count === 0 && !p.d.busy; width: Math.min(420, lv.width); anchors.horizontalCenter: parent.horizontalCenter; y: 60; icon: "puzzle"; title: App.t.modNone; sub: App.t.modNoneSub }
    }
}
