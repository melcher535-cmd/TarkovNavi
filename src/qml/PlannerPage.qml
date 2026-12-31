import QtQuick
import QtQuick.Controls.Basic
import "."

Item {
    id: p
    property string tab: "today"
    property string q: ""
    property string keyView: "need"
    property int tick: 0
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    readonly property var trades: visible && (tab === "barters" || tab === "crafts") ? (App.traderLv, tick, App.trades(tab, q)) : []
    readonly property var keyRows: visible && tab === "keys" ? (tick, App.keyring(keyView, q)) : []
    Connections { target: App; enabled: p.visible; function onPlanChanged() { p.tick++ } }

    component ItemPic: Rectangle {
        id: ip
        property var item: ({})
        property string src: item.icon || ""
        property int count: 0
        width: 46; height: 46; radius: 12; color: Theme.dark ? "#3a3a40" : "#ececf1"
        Component.onCompleted: if (!src) App.needIcon(item.id || "")
        Connections { target: App; enabled: !ip.src; function onIconReady(i, u) { if (i === ip.item.id) ip.src = u } }
        Image { anchors.fill: parent; anchors.margins: 3; source: ip.src; asynchronous: true; fillMode: Image.PreserveAspectFit; mipmap: true }
        Rectangle { visible: ip.count > 1; anchors { right: parent.right; bottom: parent.bottom; margins: -3 } width: ct.width + 10; height: 17; radius: 9; color: Theme.accent; Txt { id: ct; anchors.centerIn: parent; text: ip.count; size: 10; weight: Font.Bold; color: "#ffffff" } }
        ToolTip.visible: hh.hovered && !!item.name; ToolTip.text: item.name || ""; ToolTip.delay: 350
        HoverHandler { id: hh }
    }

    Segmented { id: tabs; width: parent.width; value: p.tab; onPicked: k => { p.tab = k; sf.text = "" } options: [{ key: "today", text: App.t.today }, { key: "timer", text: App.t.timer }, { key: "level", text: App.t.levelPlan }, { key: "hideout", text: App.t.hideout }, { key: "keys", text: App.t.keyring }, { key: "barters", text: App.t.barters }, { key: "crafts", text: App.t.crafts }, { key: "alerts", text: App.t.alerts }, { key: "news", text: App.t.news + (App.newsCount ? " · " + App.newsCount : "") }] }
    Item {
        id: bar
        visible: ["keys", "barters", "crafts", "alerts"].includes(p.tab); y: 46; width: parent.width; height: visible ? 34 : 0
        SearchField { id: sf; width: 260; placeholder: p.tab === "keys" ? App.t.kSearch : App.t.itemSearch; onTextChanged: { p.q = text; if (p.tab === "alerts") hits.go() } }
        Segmented { visible: p.tab === "keys"; x: 274; width: 260; value: p.keyView; onPicked: k => p.keyView = k; options: [{ key: "need", text: App.t.kNeed }, { key: "own", text: App.t.kOwn }, { key: "all", text: App.t.kAll }] }
        Row { visible: p.tab === "barters"; anchors.right: parent.right; spacing: 12; height: 34; Txt { text: App.t.traderLv; color: Theme.secondary; anchors.verticalCenter: parent.verticalCenter } Stepper { anchors.verticalCenter: parent.verticalCenter; value: App.traderLv; from: 1; to: 4; onMoved: v => App.setTraderLv(v) } }
        Txt { visible: p.tab === "crafts" || p.tab === "alerts"; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: p.tab === "alerts" ? App.t.alertSub : App.t.tradeSub; size: 11; color: Theme.tertiary }
    }

    TimerPage { visible: p.visible && p.tab === "timer"; y: 56; width: parent.width; height: parent.height - 56 }
    LevelPage { visible: p.visible && p.tab === "level"; y: 56; width: parent.width; height: parent.height - 56 }
    NewsPage { visible: p.visible && p.tab === "news"; y: 56; width: parent.width + 12; height: parent.height - 56 }

    // ---------- Heute ----------
    Column {
        visible: p.tab === "today"; y: 56; width: parent.width; spacing: 16
        Rectangle {
            width: parent.width; height: 104; radius: 24; border.width: 1; border.color: Theme.separator
            gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Theme.dark ? "#1f3350" : "#dcebff" } GradientStop { position: 1; color: Theme.dark ? "#33244a" : "#f0e4ff" } }
            Row { x: 26; anchors.verticalCenter: parent.verticalCenter; spacing: 16
                Txt { text: App.t.todaySub; size: 20; weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
                Btn { icon: "minus"; anchors.verticalCenter: parent.verticalCenter; onClicked: App.setHours(App.hours - 0.5) }
                Txt { text: App.hours.toLocaleString(Qt.locale(App.lang), "f", App.hours % 1 ? 1 : 0) + " " + App.t.hoursShort; size: 32; weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
                Btn { icon: "plus"; anchors.verticalCenter: parent.verticalCenter; onClicked: App.setHours(App.hours + 0.5) } }
            Column { anchors { right: parent.right; rightMargin: 26; verticalCenter: parent.verticalCenter } Txt { anchors.right: parent.right; text: App.today.raids.length + " " + App.t.todayFit; size: 16; weight: Font.Bold; color: Theme.accent } Txt { anchors.right: parent.right; text: App.today.targets + " " + (App.today.targets === 1 ? App.t.target : App.t.targets) + " · ~" + App.today.minutes + " " + App.t.minutes; color: Theme.secondary } }
        }
        Repeater {
            model: App.today.raids
            Rectangle {
                id: tr
                required property var modelData
                required property int index
                width: parent.width; height: 74; radius: 20; color: th.hovered ? (Theme.dark ? "#333338" : "#f7f7fa") : p.card; border.width: 1; border.color: Theme.separator
                Rectangle { x: 18; width: 36; height: 36; radius: 18; color: Theme.accent; anchors.verticalCenter: parent.verticalCenter; Txt { anchors.centerIn: parent; text: tr.index + 1; color: "#ffffff"; size: 16; weight: Font.Bold } }
                Column { x: 70; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 220; spacing: 3; Txt { text: tr.modelData.name; size: 16; weight: Font.DemiBold } Txt { text: tr.modelData.titles; size: 12; color: Theme.secondary; width: parent.width; elide: Text.ElideRight } }
                Column { anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter } Txt { anchors.right: parent.right; text: "~" + tr.modelData.minutes + " " + App.t.minutes; weight: Font.Bold; size: 15 } Txt { anchors.right: parent.right; text: tr.modelData.count + " " + (tr.modelData.count === 1 ? App.t.target : App.t.targets); size: 12; color: Theme.accent } }
                HoverHandler { id: th; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: App.openRaid(tr.modelData.map, tr.modelData.quests) }
            }
        }
    }

    // ---------- Versteck ----------
    ListView {
        id: hl
        visible: p.tab === "hideout"; y: 50; width: parent.width + 12; height: parent.height - 50; clip: true; spacing: 10; model: visible ? App.hideoutPlan : []; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        header: Item { width: hl.width; height: 34; Txt { text: App.t.hidePlan + " · " + App.t.hidePlanSub; color: Theme.secondary } }
        delegate: Rectangle {
            id: hd
            required property var modelData
            width: hl.width - 12; height: 82; radius: 20; color: p.card; border.width: 1; border.color: Theme.separator; opacity: modelData.blocked ? 0.62 : 1
            Column { x: 20; anchors.verticalCenter: parent.verticalCenter; width: 250; spacing: 3
                Txt { text: hd.modelData.name; size: 15; weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight }
                Txt { text: App.t.level2 + " " + hd.modelData.level + (hd.modelData.time ? " · " + hd.modelData.time : ""); size: 12; color: Theme.secondary }
                Txt { visible: text; text: hd.modelData.blocked ? App.t.needsFirst + ": " + hd.modelData.blocked : hd.modelData.traders; size: 11; color: Theme.orange; width: parent.width; elide: Text.ElideRight } }
            Row { x: 284; anchors.verticalCenter: parent.verticalCenter; spacing: 9; clip: true; width: parent.width - 284 - 240; Repeater { model: hd.modelData.missing; ItemPic { required property var modelData; item: modelData; count: modelData.count; border.width: modelData.fir ? 1.5 : 0; border.color: Theme.orange } } }
            Row { anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter } spacing: 14; Txt { text: hd.modelData.cost; size: 15; weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter } Btn { text: App.t.built; icon: "check"; tint: Theme.green; onClicked: App.setStation(hd.modelData.id, hd.modelData.level) } }
        }
    }

    // ---------- Schlüssel ----------
    GridView {
        id: kg
        visible: p.tab === "keys"; y: 94; width: parent.width + 12; height: parent.height - 94; clip: true; model: p.keyRows; cellWidth: Math.floor((width - 12) / 3); cellHeight: 96; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        property real keep: 0
        onContentYChanged: if (moving) keep = contentY
        onModelChanged: contentY = Math.min(keep, Math.max(0, contentHeight - height))
        delegate: Item {
            id: kd
            required property var modelData
            width: kg.cellWidth; height: kg.cellHeight
            Rectangle {
                anchors { fill: parent; rightMargin: 12; bottomMargin: 12 } radius: 18; color: p.card; border.width: 1; border.color: kd.modelData.sell ? Theme.red : kd.modelData.now ? Theme.orange : Theme.separator
                ItemPic { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 54; height: 54; item: kd.modelData }
                Column { anchors { left: parent.left; leftMargin: 78; right: kc.left; rightMargin: 6; verticalCenter: parent.verticalCenter } spacing: 2
                    Txt { text: kd.modelData.name; size: 12; weight: Font.DemiBold; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                    Txt { text: (kd.modelData.sell ? App.t.kSell + " · " : "") + kd.modelData.price + (kd.modelData.maps ? " · " + kd.modelData.maps : ""); size: 11; color: kd.modelData.sell ? Theme.red : Theme.secondary; width: parent.width; elide: Text.ElideRight }
                    Txt { visible: text; text: kd.modelData.quests; size: 11; color: Theme.orange; width: parent.width; elide: Text.ElideRight } }
                Check { id: kc; anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } checked: kd.modelData.own; tint: Theme.green; onToggled: App.toggleKey(kd.modelData.id) }
            }
        }
        Empty { visible: kg.count === 0; anchors.centerIn: parent; width: 300; icon: "key-round"; title: App.t.kNone; sub: App.t.kNoneSub }
    }

    // ---------- Tauschen / Herstellen ----------
    ListView {
        id: tl
        visible: p.tab === "barters" || p.tab === "crafts"; y: 94; width: parent.width + 12; height: parent.height - 94; clip: true; spacing: 9; model: p.trades; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        delegate: Rectangle {
            id: td
            required property var modelData
            width: tl.width - 12; height: 74; radius: 20; color: p.card; border.width: 1; border.color: Theme.separator
            Row { x: 16; anchors.verticalCenter: parent.verticalCenter; spacing: 9; width: 300; clip: false; Repeater { model: td.modelData.from.slice(0, 5); ItemPic { required property var modelData; item: modelData; count: modelData.count; opacity: modelData.count ? 1 : 0.5 } } }
            Icon { x: 306; anchors.verticalCenter: parent.verticalCenter; name: "arrow-right-left"; color: Theme.tertiary; size: 18 }
            ItemPic { x: 344; anchors.verticalCenter: parent.verticalCenter; width: 52; height: 52; item: td.modelData; count: td.modelData.count }
            Column { x: 412; width: parent.width - 412 - (p.tab === "crafts" ? 230 : 200); anchors.verticalCenter: parent.verticalCenter; spacing: 3
                Txt { text: td.modelData.name; weight: Font.DemiBold; size: 14; width: parent.width; elide: Text.ElideRight }
                Txt { text: td.modelData.who + " " + td.modelData.lv + (td.modelData.time ? " · " + (td.modelData.time >= 60 ? Math.round(td.modelData.time / 60) + " h" : td.modelData.time + " min") : "") + " · " + td.modelData.cost + " → " + td.modelData.value; size: 12; color: Theme.secondary; width: parent.width; elide: Text.ElideRight }
                Txt { visible: !!td.modelData.save; text: td.modelData.save + " " + App.t.cheaper; size: 11; color: Theme.accent } }
            Btn { visible: p.tab === "crafts"; anchors { right: parent.right; rightMargin: 170; verticalCenter: parent.verticalCenter } icon: "timer"; Accessible.name: App.t.timer; onClicked: App.startCraft(td.modelData.craft) }
            Column { anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter } Txt { anchors.right: parent.right; text: td.modelData.profit; size: 17; weight: Font.Bold; color: td.modelData.good ? Theme.green : Theme.red } Txt { anchors.right: parent.right; text: p.tab === "crafts" ? td.modelData.hour + " " + App.t.perHour : App.t.profit; size: 11; color: Theme.secondary } }
        }
    }

    // ---------- Preisalarm ----------
    Item {
        visible: p.tab === "alerts"; y: 94; width: parent.width; height: parent.height - 94
        property string sel: ""
        id: al
        Column {
            id: hits
            property var rows: []
            function go() { App.setCheckQuery(p.q); rows = []; for (let i = 0; i < Math.min(6, App.checkModel.count); i++) rows.push(App.checkModel.data(App.checkModel.index(i, 0), 257)); rowsChanged() }
            width: 420; spacing: 4
            Txt { visible: hits.rows.length === 0; text: App.t.alertAdd; color: Theme.secondary; topPadding: 6 }
            Repeater {
                model: hits.rows
                Rectangle {
                    id: ar
                    required property var modelData
                    readonly property int price: App.fleaPrice(modelData.id)
                    property int target: Math.round(price / 1000) * 1000 || 1000
                    readonly property int step: price > 200000 ? 10000 : price > 20000 ? 1000 : 500
                    width: hits.width; height: al.sel === modelData.id ? 96 : 50; radius: 16; color: p.card; border.width: 1; border.color: al.sel === modelData.id ? Theme.accent : Theme.separator; clip: true
                    Behavior on height { NumberAnimation { duration: Theme.moving ? 200 : 0; easing.type: Easing.OutCubic } }
                    MouseArea { width: parent.width; height: 50; cursorShape: Qt.PointingHandCursor; onClicked: al.sel = al.sel === ar.modelData.id ? "" : ar.modelData.id }
                    Txt { x: 16; y: 16; text: ar.modelData.name; weight: Font.DemiBold; width: 270; elide: Text.ElideRight }
                    Txt { anchors { right: parent.right; rightMargin: 16 } y: 16; text: ar.price ? ar.price.toLocaleString(Qt.locale(App.lang), "f", 0) + " ₽" : "–"; color: Theme.secondary }
                    Row { x: 14; y: 54; spacing: 8
                        Btn { icon: "minus"; implicitHeight: 28; onClicked: ar.target = Math.max(ar.step, ar.target - ar.step) }
                        Txt { width: 96; horizontalAlignment: Text.AlignHCenter; text: ar.target.toLocaleString(Qt.locale(App.lang), "f", 0) + " ₽"; weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
                        Btn { icon: "plus"; implicitHeight: 28; onClicked: ar.target += ar.step }
                        Btn { text: App.t.alertBelow; icon: "arrow-down"; size: 11; implicitHeight: 28; onClicked: { App.setAlert(ar.modelData.id, ar.target, false); al.sel = "" } }
                        Btn { text: App.t.alertAbove; icon: "arrow-up"; size: 11; implicitHeight: 28; onClicked: { App.setAlert(ar.modelData.id, ar.target, true); al.sel = "" } } }
                }
            }
        }
        ListView {
            id: aa
            x: 440; width: parent.width - 440; height: parent.height; clip: true; spacing: 8; model: App.alerts; boundsBehavior: Flickable.StopAtBounds
            delegate: Rectangle {
                id: ad
                required property var modelData
                width: aa.width; height: 66; radius: 18; color: p.card; border.width: modelData.hit ? 2 : 1; border.color: modelData.hit ? Theme.green : Theme.separator
                ItemPic { x: 12; anchors.verticalCenter: parent.verticalCenter; item: ad.modelData }
                Column { x: 72; width: parent.width - 130; anchors.verticalCenter: parent.verticalCenter; spacing: 3; Txt { text: ad.modelData.name; weight: Font.DemiBold; size: 14; width: parent.width; elide: Text.ElideRight } Txt { text: (ad.modelData.above ? App.t.alertAbove : App.t.alertBelow) + " " + ad.modelData.target + " · " + App.t.alertNow + " " + ad.modelData.now; size: 12; color: ad.modelData.hit ? Theme.green : Theme.secondary } }
                Btn { anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } icon: "trash-2"; tint: Theme.red; onClicked: App.setAlert(ad.modelData.id, 0, false) }
            }
            Empty { visible: aa.count === 0; anchors.centerIn: parent; width: 260; icon: "bell"; title: App.t.alertNone }
        }
    }
}
