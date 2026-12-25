import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Shapes
import "."

// Kassenbuch: Einsatz und Ausbeute je Raid.
Column {
    id: p
    readonly property var d: App.cash
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    property string edit: ""
    spacing: 14
    component Num: Rectangle { property alias text: ti.text; property string hint; width: 118; height: 30; radius: 15; color: Theme.fill
        TextInput { id: ti; anchors { fill: parent; leftMargin: 12; rightMargin: 30 } verticalAlignment: TextInput.AlignVCenter; color: Theme.label; font.family: Theme.font; font.pixelSize: 13; clip: true; validator: RegularExpressionValidator { regularExpression: /\d{0,6}/ } selectByMouse: true
            Txt { visible: !ti.text; anchors.verticalCenter: parent.verticalCenter; text: parent.parent.hint; size: 12; color: Theme.secondary } }
        Txt { anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } text: App.t.thousand; size: 10; color: Theme.tertiary } }
    Row {
        spacing: 14
        Rectangle {
            width: p.width * 0.56 - 7; height: 190; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator
            Txt { x: 20; y: 16; text: App.t.cashTotal; color: Theme.secondary }
            Txt { x: 20; y: 34; text: p.d.count ? p.d.total : "–"; size: 34; weight: Font.Bold; color: !p.d.count ? Theme.label : p.d.good ? Theme.green : Theme.red }
            Txt { x: 20; y: 80; text: p.d.average + " " + App.t.cashAvg + " · " + p.d.hour + " " + App.t.cashHour; size: 12; color: Theme.secondary }
            Shape {
                id: gr
                x: 20; y: 106; width: parent.width - 40; height: 66; visible: p.d.line.length > 1; preferredRendererType: Shape.CurveRenderer
                readonly property real lo: Math.min(0, ...p.d.line)
                readonly property real hi: Math.max(1, ...p.d.line)
                ShapePath { strokeColor: p.d.good ? Theme.green : Theme.red; strokeWidth: 3; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; capStyle: ShapePath.RoundCap
                    PathPolyline { path: p.d.line.map((v, i) => Qt.point(i * gr.width / Math.max(1, p.d.line.length - 1), gr.height * (1 - (v - gr.lo) / (gr.hi - gr.lo)))) } }
            }
        }
        Rectangle {
            width: p.width * 0.44 - 7; height: 190; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator
            Txt { x: 20; y: 16; text: App.t.cashMaps; size: 15; weight: Font.DemiBold }
            Column { id: mc; x: 20; y: 46; width: parent.width - 40; spacing: 9
                Txt { visible: p.d.maps.length === 0; text: App.t.cashNone; color: Theme.secondary }
                Repeater { model: p.d.maps.slice(0, 4); Item { id: m; required property var modelData; width: mc.width; height: 26
                    Txt { text: m.modelData.name + "  ·  " + m.modelData.n; size: 12; weight: Font.Medium } Txt { anchors.right: parent.right; text: m.modelData.avg; size: 12; weight: Font.Bold; color: m.modelData.good ? Theme.green : Theme.red }
                    Rectangle { y: 19; width: parent.width; height: 5; radius: 3; color: Theme.fill; Rectangle { height: 5; radius: 3; width: parent.width * m.modelData.f; color: m.modelData.good ? Theme.green : Theme.red } } } } }
        }
    }
    Txt { text: App.t.cashNote; size: 12; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap }
    Empty { visible: p.d.rows.length === 0; width: parent.width; topPadding: 20; icon: "wallet"; title: App.t.diaryNone; sub: App.t.diaryNoneSub }
    ListView {
        id: lv
        width: parent.width; height: Math.min(contentHeight, 420); clip: true; spacing: 8; model: p.d.rows; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        delegate: Rectangle {
            id: r
            required property var modelData
            readonly property bool on: p.edit === modelData.id
            width: lv.width - 12; height: 54; radius: 17; color: p.card; border.width: on ? 2 : 1; border.color: on ? Theme.accent : Theme.separator
            Icon { x: 18; anchors.verticalCenter: parent.verticalCenter; name: r.modelData.result === "dead" ? "skull" : r.modelData.result ? "check" : "circle-dot"; size: 16; color: r.modelData.result === "dead" ? Theme.red : r.modelData.result ? Theme.green : Theme.tertiary }
            Txt { x: 46; anchors.verticalCenter: parent.verticalCenter; text: r.modelData.map; weight: Font.DemiBold; size: 14 }
            Txt { x: 220; anchors.verticalCenter: parent.verticalCenter; text: r.modelData.when; size: 12; color: Theme.secondary }
            Row {
                visible: r.on; anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } spacing: 8
                Num { id: a; hint: App.t.stake; text: r.modelData.has ? Math.round(r.modelData.stake / 1000) : "" }
                Num { id: b; hint: App.t.gainOut; text: r.modelData.has ? Math.round(r.modelData.gain / 1000) : r.modelData.result === "dead" ? "0" : "" }
                Btn { icon: "check"; style: "filled"; tint: Theme.green; onClicked: { App.setCash(r.modelData.id, Number(a.text || 0) * 1000, Number(b.text || 0) * 1000); p.edit = "" } }
                Btn { visible: r.modelData.has; icon: "trash-2"; onClicked: { App.clearCash(r.modelData.id); p.edit = "" } }
            }
            Row {
                visible: !r.on; anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } spacing: 12
                Txt { visible: r.modelData.has; text: r.modelData.sum; size: 16; weight: Font.Bold; color: r.modelData.good ? Theme.green : Theme.red; anchors.verticalCenter: parent.verticalCenter }
                Btn { text: r.modelData.has ? "" : App.t.cashAdd; icon: "pencil"; size: 12; onClicked: p.edit = r.modelData.id }
            }
        }
    }
}
