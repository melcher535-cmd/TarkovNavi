import QtQuick
import "."

// Die zwei gleichzeitig laufenden Ingame-Uhrzeiten (Auswahl im Spiel links/rechts).
Row {
    spacing: 14
    height: 32
    Accessible.name: App.t.tarkovTime
    Repeater {
        model: [{ t: App.clock.a, n: App.clock.aNight }, { t: App.clock.b, n: App.clock.bNight }]
        Row {
            required property var modelData
            spacing: 6; anchors.verticalCenter: parent.verticalCenter
            Icon { name: parent.modelData.n ? "moon" : "sun"; color: parent.modelData.n ? Theme.purple : Theme.orange; size: 15; anchors.verticalCenter: parent.verticalCenter }
            Txt { text: parent.modelData.t; weight: Font.DemiBold; font.features: { "tnum": 1 } anchors.verticalCenter: parent.verticalCenter }
        }
    }
}
