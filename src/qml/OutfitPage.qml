import QtQuick
import QtQuick.Controls.Basic
import "."

// Ausrüstungs-Planer: Budget rein, Waffe, Munition, Weste und Helm raus.
Item {
    id: p
    signal build(string gun)
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    readonly property var o: visible ? App.outfit : ({})
    readonly property int budget: App.outfitOpt.budget
    readonly property int step: budget >= 1000000 ? 100000 : budget >= 300000 ? 50000 : 25000
    Column {
        width: parent.width; spacing: 14
        Rectangle {
            width: parent.width; height: 112; radius: 24; border.width: 1; border.color: Theme.separator
            gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Theme.dark ? "#1c3a2a" : "#ddf5e4" } GradientStop { position: 1; color: Theme.dark ? "#1f3350" : "#dcebff" } }
            Column { x: 26; anchors.verticalCenter: parent.verticalCenter; spacing: 6
                Txt { text: App.t.outBudget; color: Theme.secondary }
                Row { spacing: 14
                    Btn { icon: "minus"; anchors.verticalCenter: parent.verticalCenter; onClicked: App.setOutfit(p.budget - p.step, App.outfitOpt.style) }
                    Txt { text: p.budget.toLocaleString(Qt.locale(App.lang), "f", 0) + " ₽"; size: 32; weight: Font.Bold; font.features: { "tnum": 1 } }
                    Btn { icon: "plus"; anchors.verticalCenter: parent.verticalCenter; onClicked: App.setOutfit(p.budget + p.step, App.outfitOpt.style) } } }
            Column { anchors { right: parent.right; rightMargin: 26; verticalCenter: parent.verticalCenter } spacing: 10
                Segmented { width: 330; value: App.outfitOpt.style; onPicked: k => App.setOutfit(p.budget, k); options: ["balanced", "attack", "defence"].map(k => ({ key: k, text: App.t["st_" + k] })) }
                Row { anchors.right: parent.right; spacing: 6; Repeater { model: [100000, 250000, 500000, 1000000]; Btn { required property int modelData; text: modelData >= 1000000 ? "1 Mio" : modelData / 1000 + " " + App.t.thousand; size: 11; implicitHeight: 26; active: p.budget === modelData; onClicked: App.setOutfit(modelData, App.outfitOpt.style) } } } }
        }
        Empty { visible: p.o.none === true; width: parent.width; topPadding: 40; icon: "wallet"; title: App.t.outNone }
        Grid {
            columns: 2; spacing: 14; width: parent.width
            Repeater {
                model: p.o.rows || []
                Rectangle {
                    id: it
                    required property var modelData
                    required property int index
                    property string src: modelData.pic || modelData.icon || ""
                    width: (p.width - 14) / 2; height: 132; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator
                    Component.onCompleted: if (!src) App.needIcon(modelData.id)
                    Connections { target: App; enabled: !it.src; function onIconReady(i, u) { if (i === it.modelData.id) it.src = u } }
                    opacity: 0; NumberAnimation on opacity { to: 1; duration: Theme.moving ? 260 + 70 * it.index : 0 }
                    Rectangle { x: 16; y: 16; width: 150; height: 100; radius: 16; color: Theme.dark ? "#3a3a40" : "#ececf1"; Image { anchors { fill: parent; margins: 10 } source: it.src; asynchronous: true; fillMode: Image.PreserveAspectFit; mipmap: true } }
                    Column { x: 182; width: parent.width - 200; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                        Txt { text: App.t["p_" + it.modelData.kind]; size: 12; color: Theme.secondary }
                        Txt { text: it.modelData.name; size: 15; weight: Font.DemiBold; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                        Txt { text: it.modelData.sub; size: 12; color: Theme.secondary; width: parent.width; elide: Text.ElideRight }
                        Txt { text: it.modelData.price; size: 16; weight: Font.Bold; color: Theme.accent } }
                }
            }
        }
        Item {
            visible: p.o.total !== undefined; width: parent.width; height: 44
            Row { anchors.verticalCenter: parent.verticalCenter; spacing: 10; Txt { id: tt; text: p.o.total || ""; size: 26; weight: Font.Bold } Txt { anchors.baseline: tt.baseline; text: (p.o.rest || "") + " " + App.t.outRest; color: Theme.secondary } }
            Btn { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: App.t.outOpen; icon: "wrench"; onClicked: p.build(p.o.gun) }
        }
        Txt { text: App.t.outNote; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap }
    }
}
