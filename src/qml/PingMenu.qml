import QtQuick
import "."

// Rechtsklick auf die Karte: Meldung ans Squad.
Popover {
    id: p
    property real px
    property real py
    width: 284; padding: 12
    onOpened: { field.text = ""; share.on = false }
    Column {
        width: parent.width; spacing: 10
        Txt { text: App.t.pingTitle; size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 4 }
        Row {
            width: parent.width
            Repeater {
                model: [{ k: "meet", i: "flag", c: Theme.accent }, { k: "enemy", i: "skull", c: Theme.red }, { k: "loot", i: "package", c: Theme.orange }, { k: "help", i: "users", c: Theme.green }]
                Item {
                    id: b
                    required property var modelData
                    width: 60; height: 66
                    Rectangle { width: 42; height: 42; radius: 21; color: b.modelData.c; anchors.horizontalCenter: parent.horizontalCenter; scale: bm.pressed ? 0.92 : bm.containsMouse ? 1.1 : 1; Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutBack } } Icon { anchors.centerIn: parent; name: b.modelData.i; color: "#ffffff"; size: 20 } }
                    Txt { text: App.t["ping_" + b.modelData.k]; size: 11; weight: Font.Medium; anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter } }
                    MouseArea { id: bm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; Accessible.name: App.t["ping_" + b.modelData.k]; onClicked: { App.sendPing(b.modelData.k, p.px, p.py); p.close() } }
                }
            }
        }
        Rectangle { width: parent.width; height: 1; color: Theme.separator }
        Txt { text: App.t.note; size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 4 }
        Rectangle { width: parent.width; height: 34; radius: 17; color: Theme.fill
            TextInput { id: field; anchors { fill: parent; leftMargin: 14; rightMargin: 14 } verticalAlignment: TextInput.AlignVCenter; color: Theme.label; font.family: Theme.font; font.pixelSize: 13; clip: true; maximumLength: 60; selectByMouse: true
                Txt { visible: !field.text; anchors.verticalCenter: parent.verticalCenter; text: App.t.noteHint; size: 12; color: Theme.secondary; width: parent.width; elide: Text.ElideRight } } }
        Row { spacing: 5; Repeater { model: ["stash", "loot", "danger", "info"]; Btn { required property string modelData; text: App.t["n_" + modelData]; size: 11; implicitHeight: 28; onClicked: { App.addNote(modelData, field.text, p.px, p.py, share.on); p.close() } } } }
        Btn { width: parent.width; text: App.t.deathHere; icon: "skull"; tint: Theme.red; size: 12; onClicked: { App.markDeath(p.px, p.py); p.close() } }
        Item { width: parent.width; height: 26; Txt { x: 4; text: App.t.noteShare; size: 12; anchors.verticalCenter: parent.verticalCenter } Toggle { id: share; anchors { right: parent.right; verticalCenter: parent.verticalCenter } onToggled: on = !on } }
    }
}
