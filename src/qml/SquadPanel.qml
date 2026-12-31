import QtQuick
import "."

Column {
    id: p
    readonly property var d: App.squadInfo
    readonly property bool joined: d.code !== ""
    spacing: 14
    component Card: Rectangle { default property alias c: cc.data; width: p.width; height: cc.height + 32; radius: 22; color: Theme.dark ? "#29292d" : "#ffffff"; border.width: 1; border.color: Theme.separator; Column { id: cc; x: 18; y: 16; width: parent.width - 36; spacing: 12 } }
    component Field: Rectangle {
        property alias text: ti.text
        property string hint
        property int limit: 24
        signal accepted()
        signal edited()
        height: 38; radius: 19; color: Theme.fill; border.width: ti.activeFocus ? 2 : 0; border.color: Theme.accent
        TextInput { id: ti; anchors { fill: parent; leftMargin: 16; rightMargin: 16 } verticalAlignment: TextInput.AlignVCenter; color: Theme.label; font.family: Theme.font; font.pixelSize: 14; clip: true; selectByMouse: true; maximumLength: parent.limit; activeFocusOnTab: true; onAccepted: parent.accepted(); onTextEdited: parent.edited() }
        Txt { visible: !ti.text; x: 16; anchors.verticalCenter: parent.verticalCenter; text: parent.hint; color: Theme.secondary; size: 14 }
    }
    Card {
        Row {
            spacing: 14
            Rectangle { width: 48; height: 48; radius: 15; color: Theme.orange; Icon { anchors.centerIn: parent; name: "users"; color: "#ffffff"; size: 24 } }
            Column { width: p.width - 100; anchors.verticalCenter: parent.verticalCenter; spacing: 3; Txt { text: App.t.squadTitle; size: 18; weight: Font.Bold } Txt { text: App.t.squadSub; color: Theme.secondary; width: parent.width; wrapMode: Text.WordWrap; size: 12 } }
        }
        Field { visible: p.d.custom && !p.joined; width: parent.width; hint: App.t.squadUrl; limit: 200; text: p.d.url; onEdited: App.setSquadUrl(text) }
        Field { width: parent.width; hint: App.t.squadName; text: p.d.name; onEdited: App.setSquadName(text) }
    }
    Card {
        visible: !p.joined
        Btn { text: App.t.squadCreate; icon: "user-plus"; style: "filled"; tint: Theme.orange; implicitHeight: 42; size: 14; width: parent.width; onClicked: App.joinSquad("") }
        Row {
            spacing: 10; width: parent.width
            Field { id: code; width: parent.width - jb.width - 10; hint: App.t.squadCode; limit: 12; onAccepted: App.joinSquad(text || "?") }
            Btn { id: jb; text: App.t.squadJoin; icon: "log-in"; implicitHeight: 38; onClicked: App.joinSquad(code.text || "?") }
        }
    }
    Card {
        visible: p.joined
        Item {
            width: parent.width; height: 48
            Txt { text: p.d.code.slice(0, 4) + " " + p.d.code.slice(4); size: 32; weight: Font.Bold; font.letterSpacing: 3; anchors.verticalCenter: parent.verticalCenter }
            Btn { icon: "copy"; implicitHeight: 38; anchors { right: parent.right; verticalCenter: parent.verticalCenter } Accessible.name: App.t.squadCopy; onClicked: App.copySquadCode() }
        }
        Txt { visible: !!p.d.error; text: p.d.error; color: Theme.red; weight: Font.Medium }
        Txt { visible: !p.d.error && p.d.members.length === 0; text: App.t.squadAlone; color: Theme.secondary }
        Repeater {
            model: p.d.members
            Item {
                id: m
                required property var modelData
                width: p.width - 36; height: 44
                Rectangle { width: 38; height: 38; radius: 19; color: m.modelData.color; opacity: m.modelData.online ? 1 : 0.4; anchors.verticalCenter: parent.verticalCenter; Txt { anchors.centerIn: parent; text: m.modelData.name.slice(0, 1).toUpperCase(); color: "#ffffff"; weight: Font.Bold; size: 16 }
                    Rectangle { anchors { right: parent.right; bottom: parent.bottom } width: 12; height: 12; radius: 6; color: m.modelData.online ? Theme.green : Theme.tertiary; border.width: 2; border.color: Theme.dark ? "#29292d" : "#ffffff" } }
                Column { x: 50; anchors.verticalCenter: parent.verticalCenter; spacing: 2; Txt { text: m.modelData.name; weight: Font.DemiBold; size: 14 } Txt { text: (m.modelData.online ? App.t.online : App.t.offline) + (m.modelData.map ? " · " + m.modelData.map : ""); size: 12; color: Theme.secondary } }
                Tag { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: m.modelData.count + " " + (m.modelData.count === 1 ? App.t.target : App.t.targets); tint: Theme.orange }
            }
        }
        Rectangle { width: parent.width; height: 1; color: Theme.separator }
        Repeater {
            model: [{ k: "squadRoute", t: App.t.squadRoute, v: p.d.route }, { k: "squadPos", t: App.t.squadPos, v: p.d.pos }]
            Item { required property var modelData; width: p.width - 36; height: 28; Txt { text: parent.modelData.t; weight: Font.Medium; anchors.verticalCenter: parent.verticalCenter } Toggle { anchors { right: parent.right; verticalCenter: parent.verticalCenter } on: parent.modelData.v; onToggled: App.toggleOption(parent.modelData.k) } }
        }
        Btn { text: App.t.squadLeave; style: "plain"; tint: Theme.red; onClicked: App.leaveSquad() }
    }
}
