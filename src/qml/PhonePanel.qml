import QtQuick
import "."

Column {
    id: p
    readonly property var d: App.phone
    spacing: 12
    Item {
        width: parent.width; height: 28
        Txt { text: App.t.phone; size: 17; weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
        Toggle { anchors { right: parent.right; verticalCenter: parent.verticalCenter } on: p.d.on; onToggled: App.togglePhone() }
    }
    Txt { text: App.t.phoneSub; color: Theme.secondary; size: 12; width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.2 }
    Rectangle {
        visible: !!p.d.qr; width: 232; height: 232; radius: 22; color: "#ffffff"; anchors.horizontalCenter: parent.horizontalCenter
        Image { anchors.fill: parent; anchors.margins: 14; source: p.d.qr; smooth: false; cache: false; fillMode: Image.PreserveAspectFit }
        scale: visible ? 1 : 0.8
        Behavior on scale { NumberAnimation { duration: 380; easing.type: Easing.OutBack } }
    }
    Txt { visible: !!p.d.error; text: p.d.error; color: Theme.red; width: parent.width; wrapMode: Text.WordWrap }
    Row { visible: !!p.d.qr; spacing: 10; anchors.horizontalCenter: parent.horizontalCenter
        Btn { icon: "copy"; text: App.t.linkCopied.split(" ")[0]; onClicked: App.copyPhoneLink() }
        Btn { icon: "refresh-cw"; text: App.t.phoneNew; onClicked: App.newPhoneLink() } }
    Txt { visible: p.d.on; text: App.t.phoneWall; color: Theme.tertiary; size: 11; width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.2 }
}
