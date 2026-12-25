import QtQuick
import QtQuick.Controls.Basic
import "."

Item {
    id: p
    property string view: "maps"
    Connections { target: App; function onSettingsChanged() { if (p.view === "mods" && App.gameMode !== "spt") p.view = "maps" } }
    property bool logoOn: true
    property alias logo: logo
    signal opening(rect from, color tint, string icon, string name, string id)
    signal entered()
    Rectangle { anchors.fill: parent; color: Theme.base }
    Flickable {
        anchors.fill: parent; contentHeight: col.height + 90; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Bar {}
        Column {
            id: col
            y: 54; width: Math.min(1120, parent.width - 96); x: (parent.width - width) / 2; spacing: 26
            Item {
                width: parent.width; height: 68
                Image { id: logo; opacity: p.logoOn ? 1 : 0; source: assets + "icon_256.png"; mipmap: true; width: 68; height: 68 }
                Column {
                    anchors { left: logo.right; leftMargin: 18; verticalCenter: logo.verticalCenter } spacing: 4
                    Row {
                        spacing: 12
                        Txt { text: App.t.chooseMap; size: 34; weight: Font.Bold }
                        Tag { anchors.verticalCenter: parent.verticalCenter; text: ({ pve: "Live · PvE", pvp: "Live · PvP", spt: "SPT" })[App.gameMode]; tint: App.gameMode === "spt" ? Theme.purple : Theme.green }
                    }
                    Txt { text: App.t.chooseMapSub; size: 15; color: Theme.secondary }
                }
                Row {
                    anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 10
                    Clock {}
                    Segmented { width: 160; value: App.faction; onPicked: k => App.setFaction(k); options: [{ key: "BEAR", text: "BEAR" }, { key: "USEC", text: "USEC" }] }
                    ThemeSwitch {}
                    Btn { icon: "smartphone"; active: App.phone.on; Accessible.name: App.t.phone; onClicked: ph.toggle()
                        Popover { id: ph; x: parent.width - width; y: 40; width: 330; padding: 18; PhonePanel { width: parent.width } } }
                    Btn { icon: "settings-2"; Accessible.name: App.t.settings; onClicked: st.toggle()
                        SettingsPop { id: st; x: parent.width - width; y: 40 } }
                }
            }
            UpdatePill {}
            Segmented {
                width: parent.width; value: p.view; onPicked: k => p.view = k
                options: [{ key: "maps", text: App.t.maps }, { key: "roadmap", text: App.t.roadmap }, { key: "items", text: App.t.items }, { key: "arsenal", text: App.t.arsenal }, { key: "planner", text: App.t.planner }, { key: "hideout", text: App.t.hideout }, { key: "diary", text: App.t.diary }, { key: "squad", text: App.t.squad }].concat(App.gameMode === "spt" ? [{ key: "mods", text: App.t.mods + (App.modInfo.updates ? " · " + App.modInfo.updates : "") }] : [])
            }
            ProgressStrip { visible: p.view === "maps"; width: parent.width }
            RaidPlan { visible: p.view === "maps" && App.raidPlan.raids.length > 0; width: parent.width }
            ItemsPage { visible: p.view === "items"; width: parent.width; height: Math.max(420, p.height - 250) }
            RoadmapPage { visible: p.view === "roadmap"; width: parent.width }
            Column {
                visible: p.view === "diary"; width: parent.width; spacing: 18
                Segmented { id: dt; property string v: "raids"; width: 540; value: v; onPicked: k => v = k; options: [{ key: "raids", text: App.t.diaryRaids }, { key: "cash", text: App.t.cash }, { key: "awards", text: App.t.awards }, { key: "week", text: App.t.diaryWeek }] }
                DiaryPage { visible: p.view === "diary" && dt.v === "raids"; width: parent.width }
                Loader { active: p.view === "diary" && dt.v === "cash"; visible: active; width: parent.width; sourceComponent: CashPage { width: dt.parent.width } }
                Loader { active: p.view === "diary" && dt.v === "awards"; visible: active; width: parent.width; sourceComponent: AwardsPage { width: dt.parent.width } }
                Loader { active: p.view === "diary" && dt.v === "week"; visible: active; width: parent.width; sourceComponent: RecapCard { width: dt.parent.width } }
            }
            ArsenalPage { visible: p.view === "arsenal"; width: parent.width; height: Math.max(560, p.height - 240) }
            PlannerPage { visible: p.view === "planner"; width: parent.width; height: Math.max(480, p.height - 240) }
            HideoutPage { visible: p.view === "hideout"; width: parent.width }
            ModsPage { visible: p.view === "mods" && App.gameMode === "spt"; width: parent.width; height: Math.max(480, p.height - 240) }
            MatchCard { visible: p.view === "squad" && d.maps.length > 0; width: Math.min(560, parent.width); anchors.horizontalCenter: parent.horizontalCenter }
            SquadPanel { visible: p.view === "squad"; width: Math.min(560, parent.width); anchors.horizontalCenter: parent.horizontalCenter }
            Rectangle {
                visible: p.view === "squad" && App.board.length > 1; width: Math.min(560, parent.width); height: bc.height + 36; radius: 22; color: Theme.dark ? "#29292d" : "#ffffff"; border.width: 1; border.color: Theme.separator; anchors.horizontalCenter: parent.horizontalCenter
                Column {
                    id: bc
                    x: 18; y: 18; width: parent.width - 36; spacing: 10
                    Txt { text: App.t.board; size: 17; weight: Font.Bold }
                    Repeater { model: App.board; Item { id: bi; required property var modelData; required property int index; width: bc.width; height: 40
                        Rectangle { width: 30; height: 30; radius: 15; anchors.verticalCenter: parent.verticalCenter; color: bi.index === 0 ? Theme.orange : Theme.fillHover; Icon { visible: bi.index === 0; anchors.centerIn: parent; name: "crown"; color: "#ffffff"; size: 16 } Txt { visible: bi.index > 0; anchors.centerIn: parent; text: bi.index + 1; weight: Font.Bold } }
                        Column { x: 44; anchors.verticalCenter: parent.verticalCenter; Txt { text: bi.modelData.name; weight: bi.modelData.me ? Font.Bold : Font.DemiBold; size: 14; color: bi.modelData.me ? Theme.accent : Theme.label } Txt { text: bi.modelData.raids + " " + App.t.diaryRaids + " · " + bi.modelData.stops + " " + App.t.stops + " · " + bi.modelData.quests + " " + App.t.quests; size: 11; color: Theme.secondary } }
                        Txt { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: bi.modelData.points + " " + App.t.points; weight: Font.Bold; size: 15 } } }
                    Txt { text: App.t.boardSub; size: 11; color: Theme.tertiary }
                }
            }
            Grid {
                id: grid
                visible: p.view === "maps"
                width: parent.width; spacing: 16; columns: Math.max(2, Math.floor((width + 16) / 260))
                Repeater {
                    model: App.mapList
                    Rectangle {
                        id: c
                        required property var modelData
                        required property int index
                        readonly property color badge: ({ icebreaker: Theme.teal, terminal: Theme.orange, "the-lab": Theme.purple, "the-labyrinth": Theme.red })[modelData.id] || Theme.accent
                        readonly property string glyph: ({ icebreaker: "ship", terminal: "flag" })[modelData.id] || "map"
                        // Karten gleiten beim Öffnen nacheinander ein
                        property real enter: 0
                        opacity: enter
                        transform: Translate { y: (1 - c.enter) * 34 }
                        function play() { enter = 0; ea.restart() }
                        Component.onCompleted: play()
                        Connections { target: p; function onVisibleChanged() { if (p.visible) c.play() } function onEntered() { c.play() } }
                        SequentialAnimation { id: ea; PauseAnimation { duration: Theme.moving ? 35 * c.index : 0 } NumberAnimation { target: c; property: "enter"; to: 1; duration: Theme.moving ? 420 : 0; easing.type: Easing.OutCubic } }
                        width: (grid.width - (grid.columns - 1) * 16) / grid.columns; height: 138; radius: 22
                        color: Theme.dark ? (h.hovered ? "#333338" : "#29292d") : "#ffffff"
                        border.width: modelData.best ? 2 : 1; border.color: modelData.best ? Theme.orange : Theme.separator
                        scale: t.pressed ? 0.97 : h.hovered ? 1.025 : 1
                        Accessible.role: Accessible.Button; Accessible.name: modelData.name
                        Behavior on scale { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                        Behavior on color { ColorAnimation { duration: Theme.quick } }
                        Rectangle {
                            x: 18; y: 18; width: 36; height: 36; radius: 11
                            color: ({ icebreaker: Theme.teal, terminal: Theme.orange, "the-lab": Theme.purple, "the-labyrinth": Theme.red })[c.modelData.id] || Theme.accent
                            Icon { anchors.centerIn: parent; name: ({ icebreaker: "ship", terminal: "flag" })[c.modelData.id] || "map"; color: "#ffffff"; size: 19 }
                        }
                        Row {
                            anchors { right: parent.right; rightMargin: 16; top: parent.top; topMargin: 18 } spacing: 6
                            Tag { visible: c.modelData.quests > 0; text: c.modelData.quests + " " + App.t.quests; tint: Theme.accent }
                            Tag { visible: c.modelData.story > 0; text: c.modelData.story + " " + App.t.story; tint: Theme.purple }
                        }
                        Column {
                            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 18; bottomMargin: 16 } spacing: 3
                            Txt { text: c.modelData.name; size: 18; weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight }
                            Txt { visible: c.modelData.best; text: App.t.best + " · " + c.modelData.chosen + " " + App.t.bestSub; color: Theme.orange; size: 12; weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight }
                            Txt { visible: !c.modelData.best; text: c.modelData.id === "terminal" ? App.windowText([21, 6], App.clock.a) : c.modelData.duration + " " + App.t.minutes + " · " + c.modelData.players + " " + App.t.players; color: Theme.secondary; size: 12; width: parent.width; elide: Text.ElideRight }
                        }
                        HoverHandler { id: h; cursorShape: Qt.PointingHandCursor }
                        TapHandler { id: t; onTapped: { const o = c.mapToItem(p, 0, 0); p.opening(Qt.rect(o.x, o.y, c.width, c.height), c.badge, c.glyph, c.modelData.name, c.modelData.id) } }
                    }
                }
            }
        }
    }
}
