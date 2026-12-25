import QtQuick
import "."

Item {
    id: c
    property int shots: 0
    function fire() { if (Theme.lively) shots++ }
    Repeater {
        model: c.shots ? 70 : 0
        Rectangle {
            id: b
            required property int index
            readonly property real a: Math.random() * Math.PI * 2
            readonly property real v: 160 + Math.random() * 380
            readonly property real spin: Math.random() * 900 - 450
            property real t: 0
            x: c.width / 2 + Math.cos(a) * v * (1 - Math.pow(1 - t, 2.2)); y: c.height / 2 + Math.sin(a) * v * 0.7 * (1 - Math.pow(1 - t, 2.2)) - 130 * t + 620 * t * t
            width: 7 + index % 3 * 3; height: index % 2 ? width : width * 0.5; radius: index % 4 ? 2 : width / 2; rotation: spin * t; opacity: t < 0.7 ? 1 : (1 - t) / 0.3; visible: t > 0 && t < 1
            color: [Theme.accent, Theme.orange, Theme.green, Theme.purple, Theme.red, Theme.teal][index % 6]
            Connections { target: c; function onShotsChanged() { an.restart() } }
            NumberAnimation on t { id: an; from: 0; to: 1; duration: 2000 + b.index * 12 }
        }
    }
}
