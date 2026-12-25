import QtQuick
import "."

Rectangle {
    id: u
    readonly property var d: App.update
    visible: d.state !== ""; implicitWidth: row.width + 26; implicitHeight: 34; radius: 17; color: Theme.dark ? "#1f3b2a" : "#dff5e5"
    Rectangle { visible: u.d.state === "loading"; height: parent.height; radius: 17; width: Math.max(34, parent.width * u.d.progress); color: Theme.green; opacity: 0.35; Behavior on width { NumberAnimation { duration: 200 } } }
    Row {
        id: row
        x: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 10
        Icon { name: "download"; color: Theme.green; size: 15; anchors.verticalCenter: parent.verticalCenter }
        Txt { text: "Version " + u.d.version + " " + (u.d.state === "loading" ? Math.round(u.d.progress * 100) + " %" : App.t.updateReady); weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
        Btn { visible: u.d.state !== "loading"; implicitHeight: 26; size: 12; style: "filled"; tint: Theme.green; text: u.d.state === "ready" ? App.t.updateRestart : App.t.updateInstall; anchors.verticalCenter: parent.verticalCenter; onClicked: u.d.state === "ready" ? App.restartApp() : App.installUpdate() }
    }
}
