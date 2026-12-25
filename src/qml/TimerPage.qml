import QtQuick
import QtQuick.Controls.Basic
import "."

// Timer-Zentrale: eigene Timer links, Händler rechts.
Item {
    id: p
    property int mins: 60
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    onVisibleChanged: if (visible) App.openTimers()
    Rectangle {
        id: add
        width: parent.width * 0.52; height: 104; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator
        Rectangle { x: 16; y: 14; width: parent.width - 32; height: 34; radius: 17; color: Theme.fill
            TextInput { id: nm; anchors { fill: parent; leftMargin: 14; rightMargin: 14 } verticalAlignment: TextInput.AlignVCenter; color: Theme.label; font.family: Theme.font; font.pixelSize: 13; clip: true; maximumLength: 60; selectByMouse: true; onAccepted: go.clicked()
                Txt { visible: !nm.text; anchors.verticalCenter: parent.verticalCenter; text: App.t.timerName; color: Theme.secondary } } }
        Row { x: 16; y: 58; spacing: 8
            Btn { icon: "minus"; onClicked: p.mins = Math.max(5, p.mins - (p.mins > 120 ? 30 : p.mins > 30 ? 15 : 5)) }
            Txt { width: 84; horizontalAlignment: Text.AlignHCenter; anchors.verticalCenter: parent.verticalCenter; text: p.mins >= 60 ? Math.floor(p.mins / 60) + ":" + String(p.mins % 60).padStart(2, "0") + " h" : p.mins + " min"; size: 16; weight: Font.Bold }
            Btn { icon: "plus"; onClicked: p.mins = Math.min(2880, p.mins + (p.mins >= 120 ? 30 : p.mins >= 30 ? 15 : 5)) } }
        Btn { id: go; anchors { right: parent.right; rightMargin: 16 } y: 58; text: "Start"; icon: "timer"; style: "filled"; tint: Theme.orange; onClicked: { App.addTimer(nm.text, p.mins); nm.text = ""; nm.focus = false } }
    }
    ListView {
        id: tl
        y: 118; width: add.width + 8; height: parent.height - 118; clip: true; spacing: 8; model: App.timers.length; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        delegate: Rectangle {
            id: t
            required property int index
            readonly property var d: App.timers[index] || ({})
            width: tl.width - 8; height: 64; radius: 18; color: p.card; border.width: d.done ? 2 : 1; border.color: d.done ? Theme.green : Theme.separator; clip: true
            Rectangle { height: parent.height; radius: 18; width: parent.width * (t.d.f || 0); color: Theme.orange; opacity: 0.13; visible: !t.d.done }
            Column { x: 18; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 200; spacing: 2; Txt { text: t.d.name || ""; weight: Font.DemiBold; size: 14; width: parent.width; elide: Text.ElideRight } Txt { visible: !!t.d.auto; text: App.t.fromGame; size: 11; color: Theme.purple } }
            Txt { anchors { right: rm.left; rightMargin: 14; verticalCenter: parent.verticalCenter } text: t.d.done ? App.t.timerReady : t.d.left || ""; size: 20; weight: Font.Bold; color: t.d.done ? Theme.green : Theme.label; font.features: { "tnum": 1 } }
            Btn { id: rm; anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } icon: t.d.done ? "check" : "x"; onClicked: App.removeTimer(t.d.id) }
        }
        Empty { visible: tl.count === 0; width: tl.width; y: 40; icon: "timer"; title: App.t.timerNone; sub: App.t.timerNoneSub }
    }
    Rectangle {
        x: add.width + 20; width: parent.width - x; height: rc.height + 34; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator
        Column {
            id: rc
            x: 18; y: 16; width: parent.width - 36; spacing: 6
            Txt { text: App.t.restock; size: 16; weight: Font.Bold }
            Txt { text: App.gameMode === "spt" ? App.t.restockSpt : App.t.restockSub; size: 12; color: Theme.secondary; width: parent.width; wrapMode: Text.WordWrap; bottomPadding: 6 }
            Repeater {
                model: App.restocks.length
                Item {
                    id: r
                    required property int index
                    readonly property var d: App.restocks[index] || ({})
                    width: rc.width; height: 34
                    Txt { text: r.d.trader || ""; weight: Font.Medium; size: 14; anchors.verticalCenter: parent.verticalCenter }
                    Txt { anchors { right: tg.left; rightMargin: 14; verticalCenter: parent.verticalCenter } text: r.d.left || ""; size: 15; weight: Font.DemiBold; color: r.d.soon ? Theme.orange : Theme.secondary; font.features: { "tnum": 1 } }
                    Toggle { id: tg; anchors { right: parent.right; verticalCenter: parent.verticalCenter } on: !!r.d.on; onToggled: App.toggleRestock(r.d.trader) }
                }
            }
        }
    }
}
