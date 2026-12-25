import QtQuick
import QtQuick.Controls.Basic
import "."

Popover {
    id: p
    width: 320; height: Math.min(560, col.implicitHeight + 16)
    Column {
        id: col
        width: parent.width; spacing: 2
        MenuRow { width: parent.width; icon: "locate-fixed"; iconColor: Theme.accent; text: App.t.autoExtract; checked: App.extractKey === "auto"; onClicked: { App.setExtract("auto"); p.close() } }
        MenuRow { width: parent.width; icon: "x"; iconColor: Theme.secondary; text: App.t.noExtract; checked: App.extractKey === ""; onClicked: { App.setExtract(""); p.close() } }
        Rectangle { width: parent.width - 16; x: 8; height: 1; color: Theme.separator }
        ListView {
            id: lv
            width: parent.width; height: Math.min(330, contentHeight); clip: true; model: App.extracts; boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: Bar {}
            delegate: MenuRow { required property var modelData; width: lv.width; icon: "log-out"; iconColor: Theme.green; text: modelData.name; sub: modelData.note; checked: App.extractKey === modelData.key; onClicked: { App.setExtract(modelData.key); p.close() } }
        }
        Rectangle { width: parent.width - 16; x: 8; height: 1; color: Theme.separator }
        Item {
            width: parent.width; height: 44
            Btn { x: 6; anchors.verticalCenter: parent.verticalCenter; icon: "scan-text"; text: App.t.detect; size: 12; implicitHeight: 30; onClicked: App.scanExtracts() }
            Txt { visible: !App.scanActive; text: App.scanText; size: 11; color: Theme.secondary; anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } }
            Btn { visible: App.scanActive; text: App.scanText + " · " + App.t.showAll; style: "plain"; size: 12; anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } onClicked: App.resetScan() }
        }
        Txt { text: App.t.detectHint; size: 11; color: Theme.tertiary; width: parent.width - 20; x: 10; wrapMode: Text.WordWrap; bottomPadding: 6 }
    }
}
