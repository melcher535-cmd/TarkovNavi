import QtQuick
import QtQuick.Controls.Basic
import "."

Popup {
    id: p
    readonly property var d: App.preview
    readonly property var chk: App.timeCheck
    parent: Overlay.overlay; anchors.centerIn: parent; width: 520; modal: true; padding: 26
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 160 } NumberAnimation { property: "scale"; from: 0.9; to: 1; duration: Theme.moving ? 320 : 0; easing.type: Easing.OutBack } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 130 } }
    Overlay.modal: Rectangle { color: "#90000000" }
    background: Rectangle { radius: 30; color: Theme.popover; border.width: 1; border.color: Theme.dark ? "#30ffffff" : "#18000000" }
    component Fact: Rectangle { property string i; property string v; property string l; property color c: Theme.accent; width: (p.availableWidth - 20) / 3; height: 78; radius: 18; color: Theme.fill
        Icon { x: 14; y: 14; name: parent.i; color: parent.c; size: 17 } Txt { x: 40; y: 10; text: parent.v; size: 19; weight: Font.Bold; width: parent.width - 48; elide: Text.ElideRight } Txt { x: 14; y: 48; text: parent.l; size: 11; color: Theme.secondary; width: parent.width - 24; elide: Text.ElideRight } }
    Column {
        width: parent.width; spacing: 16
        Column { spacing: 2; Txt { text: App.t.preview; size: 12; weight: Font.DemiBold; color: Theme.secondary } Txt { text: p.d.map || ""; size: 30; weight: Font.Bold } }
        Grid { columns: 3; spacing: 10
            Fact { i: "route"; v: (p.d.stops || 0) + ""; l: App.t.stops + " · " + ((p.d.metres || 0) / 1000).toFixed(1).replace(".", App.lang === "de" ? "," : ".") + " km" }
            Fact { i: "timer"; v: "~" + (p.d.need || 0) + " " + App.t.minutes; l: App.t.routeTime; c: p.chk.tight ? Theme.red : Theme.green }
            Fact { i: "clock"; v: (p.d.duration || 0) + " " + App.t.minutes; l: p.d.best ? App.t.yourAvg + " " + p.d.best + " " + App.t.minutes : App.t.raid }
            Fact { i: "log-out"; v: p.d.extract || "–"; l: App.t.extract; c: Theme.green }
            Fact { i: "users"; v: p.d.players || "–"; l: App.t.players }
            Fact { i: "backpack"; v: App.pack.total ? App.pack.done + "/" + App.pack.total : "–"; l: App.pack.total === App.pack.done ? App.t.packDone : App.pack.total - App.pack.done + " " + App.t.still; c: App.pack.total === App.pack.done ? Theme.green : Theme.orange } }
        Rectangle { visible: !!p.d.window; width: parent.width; height: 48; radius: 16; color: Qt.rgba(Theme.orange.r, Theme.orange.g, Theme.orange.b, 0.16); Row { x: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 10; Icon { name: "moon"; color: Theme.orange } Txt { text: p.d.window || ""; weight: Font.DemiBold; color: Theme.orange } } }
        Rectangle { visible: p.chk.tight; width: parent.width; height: 48; radius: 16; color: Qt.rgba(Theme.red.r, Theme.red.g, Theme.red.b, 0.14); Txt { x: 14; anchors.verticalCenter: parent.verticalCenter; text: App.t.tightSub.replace("{}", p.chk.need).replace("{}", p.chk.left); weight: Font.DemiBold; color: Theme.red } Btn { anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } icon: "scissors"; text: App.t.shorten; size: 12; implicitHeight: 30; onClicked: App.shorten() } }
        Column { visible: (p.d.bosses || []).length > 0; width: parent.width; spacing: 8
            Txt { text: App.t.bosses; size: 12; weight: Font.DemiBold; color: Theme.secondary }
            Repeater { model: p.d.bosses || []; Item { id: b; required property var modelData; width: p.availableWidth; height: 20; Icon { name: "skull"; color: Theme.red; size: 14; anchors.verticalCenter: parent.verticalCenter } Txt { x: 24; text: b.modelData.name; weight: Font.Medium; anchors.verticalCenter: parent.verticalCenter }
                Rectangle { anchors { right: parent.right; rightMargin: 48; verticalCenter: parent.verticalCenter } width: 170; height: 6; radius: 3; color: Theme.fill; Rectangle { height: 6; radius: 3; color: Theme.red; width: parent.width * b.modelData.chance / 100 } } Txt { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: b.modelData.chance + " %"; weight: Font.DemiBold; size: 12 } } } }
        Btn { text: App.t.go; icon: "navigation"; style: "filled"; tint: Theme.green; implicitHeight: 46; size: 15; width: parent.width; enabled: (p.d.stops || 0) > 0; onClicked: { p.close(); App.startRaid() } }
    }
}
