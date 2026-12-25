import QtQuick
import "."

Column {
    id: r
    readonly property var d: App.recap
    spacing: 18
    Rectangle {
        id: pic
        width: 540; height: 600; radius: 34; anchors.horizontalCenter: parent.horizontalCenter
        gradient: Gradient { GradientStop { position: 0; color: "#24364f" } GradientStop { position: 0.55; color: "#33244a" } GradientStop { position: 1; color: "#1c1c1e" } }
        component N: Column { property string v; property string l; width: 150; spacing: 2; Txt { text: parent.v; size: 44; weight: Font.Bold; color: "#ffffff"; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 22; width: parent.width } Txt { text: parent.l; size: 14; color: "#b9bccb" } }
        Row { x: 34; y: 34; spacing: 16; Image { source: assets + "icon_256.png"; width: 58; height: 58; mipmap: true } Column { anchors.verticalCenter: parent.verticalCenter; spacing: 3; Txt { text: App.squadInfo.name || "Tarkov Navi"; size: 24; weight: Font.Bold; color: "#ffffff" } Txt { text: r.d.from + " – " + r.d.to + " · " + r.d.mode; size: 14; color: "#b9bccb" } } }
        Txt { x: 34; y: 130; text: App.t.recap; size: 32; weight: Font.Bold; color: "#ffb35c" }
        Grid { x: 34; y: 202; columns: 3; columnSpacing: 12; rowSpacing: 26
            N { v: r.d.raids; l: App.t.diaryRaids } N { v: Math.floor(r.d.minutes / 60) + ":" + String(r.d.minutes % 60).padStart(2, "0"); l: App.t.diaryTime } N { v: r.d.rate < 0 ? "–" : r.d.rate + " %"; l: App.t.diaryRate }
            N { v: r.d.stops; l: App.t.stops } N { v: r.d.quests; l: App.t.quests } N { v: r.d.longest + "’"; l: App.t.longest } }
        Rectangle { x: 34; y: 432; width: parent.width - 68; height: 92; radius: 22; color: "#22ffffff"; Icon { x: 22; anchors.verticalCenter: parent.verticalCenter; name: "map"; color: "#ffb35c"; size: 34 } Column { x: 76; anchors.verticalCenter: parent.verticalCenter; spacing: 3; Txt { text: App.t.favMap; size: 14; color: "#b9bccb" } Txt { text: r.d.map + (r.d.mapCount ? " · " + r.d.mapCount + "×" : ""); size: 24; weight: Font.Bold; color: "#ffffff" } } }
        Txt { anchors { bottom: parent.bottom; bottomMargin: 26; horizontalCenter: parent.horizontalCenter } text: "Tarkov Navi · by Deadcliff"; size: 13; color: "#8d90a0" }
    }
    Btn { anchors.horizontalCenter: parent.horizontalCenter; text: App.t.recapSave; icon: "download"; style: "filled"; implicitHeight: 42; size: 14; onClicked: pic.grabToImage(g => App.saveRecap(g), Qt.size(1080, 1200)) }
}
