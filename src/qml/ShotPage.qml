import QtQuick
import QtQuick.Controls.Basic
import "."

// Trefferrechner: Munition gegen Rüstung oder Gegner.
Item {
    id: p
    property string q: ""
    property string ammo: ""
    property string target: "pmc"
    property int cls: -1
    property int plate: 100
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    readonly property var rows: Guns.ready ? App.ammoSearch(q) : []
    readonly property var r: ammo && Guns.ready ? App.shots(ammo, cls, target, plate) : ({})
    onRowsChanged: if (!ammo && rows.length) ammo = rows[Math.min(6, rows.length - 1)].id
    Column {
        id: lft
        width: 280; height: parent.height; spacing: 10
        SearchField { width: parent.width; placeholder: App.t.ammoFind; onTextChanged: p.q = text }
        ListView {
            id: al
            width: parent.width + 8; height: parent.height - 44; clip: true; spacing: 4; model: p.rows; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
            delegate: Rectangle {
                id: ad
                required property var modelData
                readonly property bool on: p.ammo === modelData.id
                width: al.width - 12; height: 42; radius: 13; color: on ? Theme.accent : ah.hovered ? Theme.fillHover : Theme.fill
                Txt { x: 14; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 108; text: ad.modelData.name; weight: Font.DemiBold; size: 12; elide: Text.ElideRight; color: ad.on ? "#ffffff" : Theme.label }
                Txt { anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } text: ad.modelData.dmg + " / " + ad.modelData.pen; size: 12; color: ad.on ? "#ffffff" : Theme.secondary; font.features: { "tnum": 1 } }
                HoverHandler { id: ah; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: p.ammo = ad.modelData.id }
            }
        }
    }
    Empty { visible: p.r.name === undefined; x: 300; width: parent.width - 300; y: 120; icon: "target"; title: App.t.shotPick }
    Flickable {
        visible: p.r.name !== undefined; x: 304; width: parent.width - 292; height: parent.height; contentHeight: body.height + 12; clip: true; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        Column {
            id: body
            width: parent.width - 12; spacing: 14
            Rectangle {
                width: parent.width; height: oc.height + 32; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator
                Column {
                    id: oc
                    x: 18; y: 16; width: parent.width - 36; spacing: 12
                    Flow { width: parent.width; spacing: 6
                        Repeater { model: App.shotTargets; Btn { required property var modelData; text: modelData.name; size: 11; implicitHeight: 27; active: p.target === modelData.key; onClicked: p.target = modelData.key } } }
                    Row { spacing: 14
                        Txt { text: App.t.shotArmor; color: Theme.secondary; anchors.verticalCenter: parent.verticalCenter }
                        Segmented { width: 380; value: String(p.cls); onPicked: k => p.cls = Number(k); options: [{ key: "-1", text: App.t.shotUsual }, { key: "0", text: App.t.noArmor }, { key: "2", text: "2" }, { key: "3", text: "3" }, { key: "4", text: "4" }, { key: "5", text: "5" }, { key: "6", text: "6" }] } }
                    Row { spacing: 14
                        Txt { text: App.t.shotState; color: Theme.secondary; anchors.verticalCenter: parent.verticalCenter }
                        Segmented { width: 260; value: String(p.plate); onPicked: k => p.plate = Number(k); options: [{ key: "100", text: "100 %" }, { key: "70", text: "70 %" }, { key: "40", text: "40 %" }] } }
                }
            }
            Row {
                spacing: 14
                Repeater {
                    model: p.r.name !== undefined ? [{ t: App.t.shotChest, d: p.r.chest, hp: p.r.hpChest, c: p.r.cls, i: "heart" }, { t: App.t.shotHead, d: p.r.head, hp: p.r.hpHead, c: p.r.helm, i: "crosshair" }] : []
                    Rectangle {
                        id: hit
                        required property var modelData
                        width: (body.width - 14) / 2; height: 156; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator
                        Rectangle { x: 18; y: 18; width: 36; height: 36; radius: 11; color: hit.modelData.d.typical <= 2 ? Theme.green : hit.modelData.d.typical <= 6 ? Theme.orange : Theme.red; Behavior on color { ColorAnimation { duration: 250 } } Icon { anchors.centerIn: parent; name: hit.modelData.i; color: "#ffffff"; size: 19 } }
                        Column { x: 66; y: 18; Txt { text: hit.modelData.t; size: 15; weight: Font.DemiBold } Txt { text: hit.modelData.hp + " " + App.t.bossHp + " · " + (hit.modelData.c ? App.t.aClassS + " " + hit.modelData.c : App.t.noArmor); size: 12; color: Theme.secondary } }
                        Row { x: 18; y: 66; spacing: 8; Txt { id: big; text: hit.modelData.d.typical >= 80 ? "80+" : hit.modelData.d.typical; size: 40; weight: Font.Bold } Txt { anchors.baseline: big.baseline; text: App.t.shotHits + (hit.modelData.d.best !== hit.modelData.d.worst ? " · " + App.t.shotRange.replace("{}", hit.modelData.d.best).replace("{}", hit.modelData.d.worst) : ""); color: Theme.secondary } }
                        Txt { x: 18; y: 124; text: App.t.shotFirst + ": " + hit.modelData.d.chance + " %"; size: 12; color: Theme.tertiary }
                    }
                }
            }
            Rectangle {
                width: parent.width; height: 226; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator
                Txt { x: 18; y: 16; text: App.t.shotAll; weight: Font.DemiBold; size: 15 }
                Row {
                    x: 18; y: 46; width: parent.width - 36; height: 140
                    Repeater {
                        model: p.r.rows || []
                        Item {
                            id: col
                            required property var modelData
                            width: (body.width - 36) / 7; height: 160
                            readonly property real f: Math.min(1, Math.sqrt(modelData.n / 30))
                            Rectangle { id: bar; width: 34; radius: 9; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 22 } height: Math.max(8, 108 * col.f); color: col.modelData.n <= 2 ? Theme.green : col.modelData.n <= 6 ? Theme.orange : Theme.red; opacity: p.r.cls === col.modelData.cls ? 1 : 0.55; Behavior on height { NumberAnimation { duration: Theme.moving ? 420 : 0; easing.type: Easing.OutCubic } } }
                            Txt { text: col.modelData.n >= 80 ? "80+" : col.modelData.n; weight: Font.Bold; anchors { bottom: bar.top; bottomMargin: 3; horizontalCenter: parent.horizontalCenter } }
                            Txt { text: col.modelData.cls || App.t.noArmor; size: 12; color: Theme.secondary; anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter } }
                        }
                    }
                }
            }
            Txt { text: App.t.shotNote; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap }
        }
    }
}
