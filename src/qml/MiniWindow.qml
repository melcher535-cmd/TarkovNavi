import QtQuick
import QtQuick.Window
import "."

// Kleines Fenster für den zweiten Bildschirm: Ziel, Entfernung, Restzeit.
Window {
    id: m
    readonly property var g: App.raid
    readonly property bool on: g.index !== undefined
    // Vor allem anderen nur bei SPT; über dem Live-Spiel soll nichts liegen.
    flags: Qt.Window | Qt.FramelessWindowHint | (App.gameMode === "spt" ? Qt.WindowStaysOnTopHint : 0)
    title: "Tarkov Navi Mini"; width: 340; height: 150; minimumWidth: 260; minimumHeight: 120; color: "transparent"
    visible: App.mini
    onClosing: e => { if (App.mini) App.toggleMini() }
    Rectangle {
        anchors.fill: parent; radius: 22; color: Theme.dark ? "#1c1c1e" : "#f7f7fa"; border.width: 1; border.color: Theme.separator
        DragHandler { target: null; onActiveChanged: if (active) m.startSystemMove() }
        Txt { x: 18; y: 12; text: m.on ? (m.g.panic ? App.t.panic : m.g.kind === "extract" ? App.t.toExtract : App.t.nextStop + (m.g.nr ? " " + m.g.nr + "/" + m.g.count : "")) : "Tarkov Navi"; size: 12; weight: Font.DemiBold; color: m.g.panic ? Theme.red : Theme.secondary }
        Btn { anchors { right: parent.right; rightMargin: 8 } y: 6; icon: "x"; style: "plain"; tint: Theme.secondary; implicitHeight: 26; size: 12; onClicked: App.toggleMini() }
        Txt { x: 18; y: 32; width: parent.width - 36; text: m.on ? m.g.text : App.t.miniNone; size: 15; weight: Font.DemiBold; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
        Row { x: 18; anchors { bottom: parent.bottom; bottomMargin: 12 } spacing: 8; visible: m.on
            Icon { visible: !!m.g.live; name: "navigation-2"; color: Theme.accent; size: 30; rotation: m.g.turn || 0; anchors.verticalCenter: parent.verticalCenter; Behavior on rotation { RotationAnimation { duration: 300; direction: RotationAnimation.Shortest } } }
            Txt { text: m.g.live || (m.g.dist ? m.g.dist + " m" : ""); size: 30; weight: Font.Bold; color: Theme.accent; font.features: { "tnum": 1 } } }
        Column { anchors { right: parent.right; rightMargin: 18; bottom: parent.bottom; bottomMargin: 12 } visible: m.on
            Txt { anchors.right: parent.right; text: App.clock.raid; size: 24; weight: Font.Bold; color: App.clock.low ? Theme.red : Theme.label; font.features: { "tnum": 1 } } }
        MouseArea { anchors { right: parent.right; bottom: parent.bottom } width: 16; height: 16; cursorShape: Qt.SizeFDiagCursor; onPressed: m.startSystemResize(Qt.RightEdge | Qt.BottomEdge) }
    }
}
