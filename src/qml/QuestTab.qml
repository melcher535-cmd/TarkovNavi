import QtQuick
import QtQuick.Controls.Basic
import "."

Item {
    id: q
    SearchField { id: search; width: parent.width - trader.width - 8; placeholder: App.t.search; onTextChanged: App.setQuery(text) }
    Btn {
        id: trader
        anchors.right: parent.right; height: 34; icon: "sliders-horizontal"; Accessible.name: App.t.trader
        active: App.traders.some(t => !t.on); onClicked: tp.toggle()
        Popover {
            id: tp
            width: 240; y: 40; x: parent.width - width
            Column {
                width: parent.width
                Row { spacing: 8; padding: 4; Btn { text: App.t.all; onClicked: App.allTraders(true) } Btn { text: App.t.none; onClicked: App.allTraders(false) } }
                Repeater { model: App.traders; MenuRow { required property var modelData; width: tp.availableWidth; implicitHeight: 31; text: modelData.name; checked: modelData.on; onClicked: App.toggleTrader(modelData.name) } }
            }
        }
    }
    Row {
        id: filters
        y: 44; spacing: 5
        Btn { text: App.t.available; size: 11; implicitHeight: 28; active: App.availableOnly; onClicked: App.toggleFilter("availableOnly") }
        Btn { text: App.t.selectedOnly; size: 11; implicitHeight: 28; active: App.selectedOnly; onClicked: App.toggleFilter("selectedOnly") }
        Btn { text: App.t.kappaOnly; size: 11; implicitHeight: 28; active: App.kappaOnly; onClicked: App.toggleFilter("kappaOnly") }
        Btn { text: App.t.showDone; size: 11; implicitHeight: 28; active: App.showDone; onClicked: App.toggleFilter("showDone") }
    }
    ListView {
        id: list
        anchors { top: filters.bottom; topMargin: 10; left: parent.left; right: parent.right; bottom: foot.top; bottomMargin: 8; rightMargin: -10 }
        clip: true; model: App.questModel; boundsBehavior: Flickable.StopAtBounds; reuseItems: true; cacheBuffer: 400
        ScrollBar.vertical: Bar {}
        delegate: Item {
            id: d
            required property var row
            width: list.width - 10; height: 54
            Rectangle { anchors.fill: parent; anchors.bottomMargin: 2; radius: 13; color: App.detail.id === d.row.id ? Theme.fillHover : dh.hovered ? Theme.fill : "transparent" }
            HoverHandler { id: dh; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: App.open("quest", d.row.id) }
            Check { id: ck; x: 4; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: -1; checked: d.row.selected; onToggled: App.toggleQuest(d.row.id) }
            Column {
                anchors { left: ck.right; leftMargin: 7; right: tags.left; rightMargin: 6; verticalCenter: parent.verticalCenter; verticalCenterOffset: -1 } spacing: 3
                Txt { text: d.row.name; weight: Font.Medium; width: parent.width; elide: Text.ElideRight; font.strikeout: d.row.done; color: d.row.done ? Theme.secondary : Theme.label }
                Row {
                    spacing: 6
                    Rectangle { width: 7; height: 7; radius: 4; color: d.row.color; anchors.verticalCenter: parent.verticalCenter }
                    Txt { visible: d.row.active || d.row.isNew; text: d.row.isNew ? App.t.isNew : App.t.active; size: 11; weight: Font.DemiBold; color: d.row.isNew ? Theme.orange : Theme.green }
                    Txt { text: d.row.trader + (d.row.level ? " · " + App.t.level + " " + d.row.level : ""); size: 11; color: Theme.secondary }
                }
            }
            Row {
                id: tags
                anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } spacing: 6
                Row { visible: !!d.row.doneBy; spacing: 3; Icon { name: "circle-check"; size: 13; color: Theme.green } Txt { text: d.row.doneBy; size: 11; color: Theme.green; width: Math.min(70, implicitWidth); elide: Text.ElideRight } }
                Row { visible: !!d.row.mates; spacing: 3; Icon { name: "users"; size: 13; color: Theme.orange } Txt { text: d.row.mates; size: 11; color: Theme.orange; width: Math.min(70, implicitWidth); elide: Text.ElideRight } }
                Icon { visible: d.row.kappa; name: "star"; size: 13; color: Theme.orange }
                Icon { visible: d.row.placed; name: "map-pin"; size: 13; color: Theme.tertiary }
            }
        }
        Empty { visible: list.count === 0; width: parent.width - 60; anchors.centerIn: parent; icon: "list-checks"; title: App.t.noQuests; sub: App.t.noQuestsSub }
    }
    Item {
        id: foot
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 40
        Btn { text: App.t.clear; style: "plain"; enabled: App.selectedCount > 0; anchors.verticalCenter: parent.verticalCenter; onClicked: App.clearQuests() }
        Btn { text: App.t.plan + (App.selectedCount ? "  " + App.selectedCount : ""); icon: "route"; style: "filled"; implicitHeight: 38; anchors { right: parent.right; verticalCenter: parent.verticalCenter } enabled: App.canPlan; onClicked: App.planRoute() }
    }
}
