import QtQuick
import "."

// Zahl mit Minus/Plus; Mausrad und gedrückt halten zählen weiter.
Row {
    id: s
    property int value: 0
    property int from: 0
    property int to: 99
    property string suffix
    signal moved(int v)
    spacing: 4
    function step(d) { const v = Math.max(from, Math.min(to, value + d)); if (v !== value) moved(v) }
    component Knob: Rectangle {
        id: k
        property int d: 1
        property bool on: true
        width: 26; height: 26; radius: 13; color: ma.pressed ? Theme.fillHover : Theme.fill; opacity: on ? 1 : 0.35; anchors.verticalCenter: parent.verticalCenter
        Icon { anchors.centerIn: parent; name: k.d > 0 ? "plus" : "minus"; size: 13 }
        MouseArea { id: ma; anchors.fill: parent; enabled: k.on; cursorShape: Qt.PointingHandCursor; onClicked: s.step(k.d) }
        Timer { running: ma.pressed; interval: 90; repeat: true; property int n: 0; onRunningChanged: n = 0; onTriggered: if (++n > 4) s.step(k.d) }
    }
    Knob { d: -1; on: s.value > s.from; Accessible.name: "-" }
    Txt { width: Math.max(34, implicitWidth); horizontalAlignment: Text.AlignHCenter; text: s.value + s.suffix; size: 15; weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter
        WheelHandler { onWheel: e => s.step(e.angleDelta.y > 0 ? 1 : -1) } }
    Knob { d: 1; on: s.value < s.to; Accessible.name: "+" }
}
