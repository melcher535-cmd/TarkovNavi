import QtQuick
import QtQuick.Window
import QtQuick.Effects
import QtQuick.Controls.Basic
import "."

Window {
    id: win
    width: 1440; height: 900; minimumWidth: 1120; minimumHeight: 680
    visible: true; title: "Tarkov Navi"; color: Theme.base
    property string tab: "quests"
    readonly property bool hasMap: App.mapId !== ""
    readonly property bool hasDetail: App.detail.id !== undefined

    readonly property bool small: height < 760
    function enterMap(from, tint, icon, name, id) {
        if (!Theme.lively) { App.selectMap(id); return }
        morph.from = from; morph.tint = tint; morph.icon = icon; morph.name = name; morph.id = id; grow.restart()
    }
    Shortcut { sequence: "Escape"; onActivated: App.mode ? App.setMode("") : App.closeDetail() }
    Connections {
        target: App
        function onToast(m) { toast.show(m) }
        function onShowRoadmap() { App.closeDetail(); if (win.hasMap) App.selectMap(""); picker.view = "roadmap" }
        function onRouteChanged() { if ((App.route.steps || []).length && !win.hadRoute) win.tab = "route"; win.hadRoute = App.route.steps !== undefined }
    }
    property bool hadRoute: false

    MapView {
        id: map
        anchors.fill: parent; visible: win.hasMap
        insetLeft: side.x + side.width; insetRight: win.hasDetail ? inspector.width + 16 : 0
    }

    // Kartenauswahl / Laden / Fehler
    MapPicker { id: picker; anchors.fill: parent; visible: App.ready && !win.hasMap; logoOn: splash.done; onOpening: (r, c, i, n, id) => win.enterMap(r, c, i, n, id) }
    Column {
        visible: !App.ready && splash.done; anchors.centerIn: parent; width: 360; spacing: 18
        Image { source: assets + "icon_256.png"; mipmap: true; width: 96; height: 96; anchors.horizontalCenter: parent.horizontalCenter }
        Txt { text: App.error ? App.t.loadFail : App.t.loading; size: 20; weight: Font.DemiBold; anchors.horizontalCenter: parent.horizontalCenter }
        Rectangle {
            visible: !App.error; width: 220; height: 5; radius: 3; color: Theme.fill; anchors.horizontalCenter: parent.horizontalCenter
            Rectangle { height: 5; radius: 3; color: Theme.accent; width: Math.max(5, parent.width * App.progress); Behavior on width { NumberAnimation { duration: 200 } } }
        }
        Txt { visible: App.error; text: App.error; color: Theme.secondary; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter }
        Btn { visible: App.error; text: App.t.retry; style: "filled"; anchors.horizontalCenter: parent.horizontalCenter; onClicked: App.refresh() }
    }

    // ---------- Seitenleiste ----------
    Glass {
        id: side
        visible: win.hasMap; backdrop: map
        x: 14; y: 14; width: 372; height: parent.height - 28; radius: 24
        opacity: win.hasMap ? 1 : 0
        Item {
            anchors.fill: parent; anchors.margins: 16
            Item {
                id: head
                width: parent.width; height: 40
                Btn { id: back; icon: "chevron-left"; implicitHeight: 34; anchors.verticalCenter: parent.verticalCenter; Accessible.name: App.t.allMaps; onClicked: { App.closeDetail(); if (Theme.lively && morph.from.width > 0) shrink.restart(); else App.selectMap("") } }
                Column {
                    anchors { left: back.right; leftMargin: 11; right: sw.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                    Txt { text: App.mapName; size: 21; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 15; weight: Font.Bold; width: parent.width; elide: Text.ElideRight }
                }
                ThemeSwitch { id: sw; anchors { right: gear.left; rightMargin: 8; verticalCenter: parent.verticalCenter } }
                Btn { id: gear; icon: "settings-2"; implicitHeight: 34; anchors { right: parent.right; verticalCenter: parent.verticalCenter } Accessible.name: App.t.settings; onClicked: settings.toggle() }
            }
            Segmented {
                id: tabs
                y: 54; width: parent.width; value: win.tab; onPicked: k => win.tab = k
                options: [{ key: "quests", text: App.t.quests }, { key: "story", text: App.t.story }, { key: "route", text: App.t.route }, { key: "map", text: App.t.map }]
            }
            Item {
                anchors { left: parent.left; right: parent.right; top: tabs.bottom; topMargin: 14; bottom: parent.bottom }
                QuestTab { width: parent.width; height: parent.height; visible: opacity > 0; opacity: win.tab === "quests" ? 1 : 0; y: win.tab === "quests" ? 0 : 10; Behavior on opacity { NumberAnimation { duration: win.tab === "quests" ? 220 : 0 } } Behavior on y { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } } }
                StoryTab { width: parent.width; height: parent.height; visible: opacity > 0; opacity: win.tab === "story" ? 1 : 0; y: win.tab === "story" ? 0 : 10; Behavior on opacity { NumberAnimation { duration: win.tab === "story" ? 220 : 0 } } Behavior on y { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } } }
                RouteTab { width: parent.width; height: parent.height; visible: opacity > 0; opacity: win.tab === "route" ? 1 : 0; y: win.tab === "route" ? 0 : 10; Behavior on opacity { NumberAnimation { duration: win.tab === "route" ? 220 : 0 } } Behavior on y { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } } }
                InfoTab { width: parent.width; height: parent.height; visible: opacity > 0; opacity: win.tab === "map" ? 1 : 0; y: win.tab === "map" ? 0 : 10; Behavior on opacity { NumberAnimation { duration: win.tab === "map" ? 220 : 0 } } Behavior on y { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } } }
            }
        }
    }

    // ---------- Leiste oben ----------
    Glass {
        id: bar
        readonly property bool compact: win.width - x - (win.hasDetail ? inspector.width + 28 : 14) < 700
        visible: win.hasMap; backdrop: map; radius: 23
        height: 46; width: barRow.width + 14
        x: side.x + side.width + 14; y: 14
        Row {
            id: barRow
            x: 7; anchors.verticalCenter: parent.verticalCenter; spacing: 8
            Segmented { width: 124; value: App.side; onPicked: k => App.setSide(k); options: [{ key: "pmc", text: App.t.pmc }, { key: "scav", text: App.t.scav }] }
            Btn { icon: "footprints"; text: bar.compact ? "" : App.spawn.name || App.t.start; active: App.mode === "spawn"; onClicked: App.setMode("spawn") }
            Btn { id: sqBtn; icon: "users"; tint: Theme.orange; active: App.squadInfo.code !== ""; text: App.squadInfo.members.length ? String(App.squadInfo.members.length + 1) : ""; Accessible.name: App.t.squad; onClicked: sqPop.toggle() }
            Btn { id: phBtn; icon: "smartphone"; active: App.phone.on; Accessible.name: App.t.phone; onClicked: phPop.toggle() }
            Btn { id: ltBtn; icon: "coins"; tint: Theme.orange; active: !!App.loot.on; Accessible.name: App.t.lootRun; onClicked: ltPop.toggle() }
            Btn { icon: "picture-in-picture-2"; active: App.mini; Accessible.name: App.t.mini; onClicked: App.toggleMini() }
            Btn { id: exBtn; icon: "log-out"; text: bar.compact ? "" : App.extractName; onClicked: exPop.toggle() }
        }
    }
    Popover { id: sqPop; objectName: "sqPop"; width: 420; padding: 12; x: bar.x + sqBtn.x - 60; y: bar.y + bar.height + 8; SquadPanel { width: parent.width } }
    Popover { id: phPop; objectName: "phPop"; width: 330; padding: 18; x: bar.x + phBtn.x - 60; y: bar.y + bar.height + 8; PhonePanel { width: parent.width } }
    LootPop { id: ltPop; objectName: "ltPop"; x: bar.x + ltBtn.x - 60; y: bar.y + bar.height + 8 }
    MiniWindow { id: mini; objectName: "mini" }
    ExtractMenu { id: exPop; objectName: "exPop"; x: bar.x + 7 + exBtn.x + barRow.x - 7; y: bar.y + bar.height + 8 }

    // Hinweis während der Ortswahl
    Glass {
        visible: win.hasMap && App.mode !== ""; z: 4; backdrop: map; radius: 21
        height: 42; width: hint.width + 24
        x: side.x + side.width + (parent.width - side.x - side.width - width) / 2; y: parent.height - 70
        tint: Theme.popover
        Row {
            id: hint
            x: 16; anchors.verticalCenter: parent.verticalCenter; spacing: 12
            Icon { name: App.mode === "spawn" ? "footprints" : "map-pin"; color: Theme.accent; anchors.verticalCenter: parent.verticalCenter }
            Txt { text: App.mode === "spawn" ? App.t.pickSpawnHint : App.t.setPlaceHint; weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
            Btn { text: App.t.cancel; style: "plain"; anchors.verticalCenter: parent.verticalCenter; onClicked: App.setMode("") }
        }
    }

    Glass {
        visible: win.hasMap && App.raid.index === undefined && !bar.compact; backdrop: map; radius: 23
        width: mc.width + 28; height: 46; y: 14
        x: parent.width - width - 14 - (win.hasDetail ? inspector.width + 14 : 0)
        Clock { id: mc; anchors.centerIn: parent }
    }

    // ---------- Raid-Navigation ----------
    Glass {
        id: nav
        readonly property var g: App.raid
        readonly property bool on: win.hasMap && g.index !== undefined
        property var shown: ({})
        onGChanged: if (g.index !== undefined) { shown = g; swap.restart() }
        visible: on || y < parent.height; backdrop: map; radius: 26
        width: 540; height: 158
        x: map.insetLeft + (parent.width - map.insetLeft - map.insetRight - width) / 2
        y: on ? parent.height - height - 18 : parent.height + 30
        Behavior on y { NumberAnimation { duration: 460; easing.type: Easing.OutBack; easing.overshoot: 0.9 } }
        Item {
            anchors.fill: parent; anchors.margins: 18
            SequentialAnimation { id: swap; ParallelAnimation { NumberAnimation { target: goal; property: "opacity"; from: 0; to: 1; duration: 320 } NumberAnimation { target: goal; property: "slide"; from: 26; to: 0; duration: 380; easing.type: Easing.OutCubic } } }
            Item {
                id: goal
                property real slide: 0
                width: parent.width - 96; height: 64; transform: Translate { x: goal.slide }
                Rectangle {
                    width: 46; height: 46; radius: 23
                    color: nav.shown.panic ? Theme.red : nav.shown.kind === "extract" || nav.shown.kind === "done" ? Theme.green : nav.shown.kind === "story" ? Theme.purple : nav.shown.kind === "loot" ? Theme.orange : Theme.accent
                    Txt { visible: !!nav.shown.nr; anchors.centerIn: parent; text: nav.shown.nr || ""; color: "#ffffff"; size: 19; weight: Font.Bold }
                    Icon { visible: !nav.shown.nr; anchors.centerIn: parent; name: nav.shown.kind === "done" ? "check" : "log-out"; color: "#ffffff"; size: 22 }
                }
                Column {
                    x: 60; width: parent.width - 60; spacing: 3
                    Txt { text: nav.shown.panic ? App.t.panic : nav.shown.kind === "extract" ? App.t.toExtract : nav.shown.kind === "done" ? "" : App.t.nextStop + (nav.shown.live ? "" : nav.shown.dist ? " · " + nav.shown.dist + " m" : ""); visible: text; size: 12; weight: Font.DemiBold; color: Theme.secondary }
                    Txt { text: nav.shown.text || ""; size: 15; weight: Font.DemiBold; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                    Txt { visible: text; text: (nav.shown.time || []).length ? App.windowText(nav.shown.time, App.clock.a) : nav.shown.sub || ""; size: 11; color: (nav.shown.time || []).length ? Theme.orange : Theme.secondary; width: parent.width; elide: Text.ElideRight }
                }
            }
            Column {
                anchors.right: parent.right; spacing: 1
                Row {
                    visible: !!nav.g.live; spacing: 6; anchors.right: parent.right
                    Icon { name: "navigation-2"; color: Theme.accent; size: 17; rotation: nav.g.turn || 0; anchors.verticalCenter: parent.verticalCenter; Behavior on rotation { RotationAnimation { duration: 400; direction: RotationAnimation.Shortest } } }
                    Txt { text: nav.g.live || ""; size: 17; weight: Font.Bold; color: Theme.accent }
                }
                Txt { id: rt; text: App.clock.raid; size: 24; weight: Font.Bold; font.features: { "tnum": 1 } color: App.clock.low ? Theme.red : Theme.label; anchors.right: parent.right; transformOrigin: Item.Right
                    SequentialAnimation on scale { running: nav.on && App.clock.low && Theme.moving; loops: Animation.Infinite; onRunningChanged: if (!running) rt.scale = 1; NumberAnimation { to: 1.12; duration: 420; easing.type: Easing.OutQuad } NumberAnimation { to: 1; duration: 580; easing.type: Easing.InOutQuad } } }
                Txt { visible: !nav.g.live; text: App.t.left; size: 11; color: Theme.secondary; anchors.right: parent.right }
            }
            Rectangle {
                y: 76; width: parent.width; height: 4; radius: 2; color: Theme.fillHover
                Rectangle { height: 4; radius: 2; color: Theme.green; width: parent.width * Math.min(1, (nav.shown.index || 0) / Math.max(1, (nav.shown.count || 1) + (App.route.end && App.route.end.name ? 1 : 0))); Behavior on width { NumberAnimation { duration: 500; easing.type: Easing.OutCubic } } }
            }
            Btn { anchors.bottom: parent.bottom; text: App.t.raidOver; style: "plain"; tint: Theme.red; onClicked: App.endRaid() }
            Btn { anchors.bottom: parent.bottom; x: 104; icon: "siren"; tint: Theme.red; active: App.panic; Accessible.name: App.panic ? App.t.panicOff : App.t.panic; onClicked: App.togglePanic(); ToolTip.visible: pnh.hovered; ToolTip.text: App.panic ? App.t.panicOff : App.t.panic; HoverHandler { id: pnh } }
            Row {
                anchors { right: parent.right; bottom: parent.bottom } spacing: 8
                Btn { icon: App.voice ? "volume-2" : "volume-x"; tint: Theme.orange; active: App.voice; Accessible.name: App.voice ? App.t.voiceOn : App.t.voiceOff; onClicked: App.toggleVoice() }
                Btn { visible: App.live.x !== undefined; text: App.t.fromHere; icon: "navigation-2"; onClicked: App.replanFromHere() }
                Btn { icon: "chevron-left"; enabled: (nav.shown.index || 0) > 0; Accessible.name: App.t.back2; onClicked: App.raidStep(-1) }
                Btn { visible: nav.shown.kind !== "done"; text: App.t.done2; icon: "check"; style: "filled"; tint: Theme.green; onClicked: App.raidStep(1) }
            }
        }
    }

    // ---------- Zoom, Etagen, Ebenen ----------
    Glass {
        id: tools
        visible: win.hasMap; backdrop: map; radius: 22
        width: 44; height: toolCol.height + 10
        x: parent.width - width - 14 - (win.hasDetail ? inspector.width + 14 : 0); y: parent.height - height - 14
        Behavior on x { NumberAnimation { duration: Theme.smooth; easing.type: Easing.OutCubic } }
        Column {
            id: toolCol
            anchors.centerIn: parent; spacing: 2
            Btn { icon: "layers"; style: "plain"; tint: Theme.label; implicitHeight: 34; size: 15; Accessible.name: App.t.layers; onClicked: layerPop.toggle() }
            Btn { icon: "locate-fixed"; style: "plain"; tint: Theme.label; implicitHeight: 34; size: 15; Accessible.name: App.t.reset; onClicked: map.fit(true) }
            Btn { icon: "plus"; style: "plain"; tint: Theme.label; implicitHeight: 34; size: 15; Accessible.name: "Zoom +"; onClicked: map.zoomAt(map.insetLeft + (map.width - map.insetLeft - map.insetRight) / 2, map.height / 2, 1.6, true) }
            Btn { icon: "minus"; style: "plain"; tint: Theme.label; implicitHeight: 34; size: 15; Accessible.name: "Zoom -"; onClicked: map.zoomAt(map.insetLeft + (map.width - map.insetLeft - map.insetRight) / 2, map.height / 2, 1 / 1.6, true) }
        }
    }
    Glass {
        id: floors
        visible: win.hasMap && App.floors.length > 1; backdrop: map; radius: 18
        width: floorCol.width + 10; height: floorCol.height + 10
        x: tools.x + tools.width - width; y: tools.y - height - 12
        Column {
            id: floorCol
            anchors.centerIn: parent; spacing: 1
            Repeater {
                model: App.floors
                Rectangle {
                    required property var modelData
                    readonly property bool on: App.floor === modelData.index
                    width: floorW.width; height: 28; radius: 14; color: on ? Theme.accent : fh.hovered ? Theme.fill : "transparent"
                    Txt { anchors.centerIn: parent; text: parent.modelData.name; size: 12; weight: parent.on ? Font.DemiBold : Font.Medium; color: parent.on ? "#ffffff" : Theme.label }
                    HoverHandler { id: fh; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: App.setFloor(parent.modelData.index) }
                }
            }
        }
        TextMetrics { id: tm; font.family: Theme.font; font.pixelSize: 12; font.weight: Font.DemiBold; text: App.floors.reduce((a, f) => f.name.length > a.length ? f.name : a, "") }
        Item { id: floorW; width: tm.advanceWidth + 26 }
    }
    Popover {
        id: layerPop; objectName: "layerPop"
        width: 220; x: tools.x - width - 10; y: tools.y + tools.height - height
        Column {
            width: parent.width
            Repeater {
                model: [{ k: "quests", i: "target", c: Theme.accent }, { k: "extracts", i: "log-out", c: Theme.green }, { k: "transits", i: "arrow-right-left", c: Theme.teal }, { k: "bosses", i: "skull", c: Theme.red }, { k: "locks", i: "key-round", c: Theme.orange }, { k: "labels", i: "building-2", c: Theme.secondary }]
                MenuRow { required property var modelData; width: parent.width; text: modelData.k === "quests" ? App.t.questSpots : App.t[modelData.k]; icon: modelData.i; iconColor: modelData.c; checked: App.layers[modelData.k]; onClicked: App.toggleLayer(modelData.k) }
            }
            MenuRow { width: parent.width; text: App.t.deaths; icon: "skull"; iconColor: Theme.tertiary; checked: App.deathLayer; onClicked: App.toggleDeaths() }
        }
    }

    Rectangle { visible: loadRow.visible; anchors.fill: loadRow; anchors.margins: -10; anchors.leftMargin: -18; anchors.rightMargin: -18; radius: height / 2; color: Theme.popover }
    Row {
        id: loadRow
        visible: win.hasMap && App.imageState !== "ready"; spacing: 10
        x: map.insetLeft + (map.width - map.insetLeft - map.insetRight - width) / 2; y: 86
        Txt { text: App.imageState === "error" ? App.t.mapFail : App.t.loadingMap; color: Theme.secondary; weight: Font.Medium; anchors.verticalCenter: parent.verticalCenter }
        Btn { visible: App.imageState === "error"; text: App.t.retry; onClicked: App.retryImage() }
    }

    Rectangle {
        visible: win.hasMap && (App.sketch || !!App.mapInfo.credit) && App.imageState === "ready" && !App.mode && App.raid.index === undefined
        anchors { bottom: parent.bottom; bottomMargin: 20 } x: map.insetLeft + (map.width - map.insetLeft - map.insetRight - width) / 2
        width: sk.width + 32; height: 32; radius: 16; color: Theme.popover
        Txt { id: sk; anchors.centerIn: parent; text: App.sketch ? App.t.sketchHint : App.t.mapBy + " " + App.mapInfo.credit; size: 12; color: Theme.secondary }
    }

    Glass {
        id: inspector
        visible: win.hasDetail; backdrop: win.hasMap ? map : picker; radius: 24
        width: 360; height: parent.height - 28; y: 14
        x: win.hasDetail ? parent.width - width - 14 : parent.width
        Behavior on x { NumberAnimation { duration: Theme.smooth; easing.type: Easing.OutCubic } }
        Inspector { anchors.fill: parent }
    }

    SettingsPop { id: settings; objectName: "settings"; x: 14 + 372 + 10; y: 14 }
    Txt { text: "© by Deadcliff"; size: 11; color: Theme.tertiary; visible: !win.hasMap; anchors { right: parent.right; bottom: parent.bottom; margins: 16 } }

    // Letzte fünf Minuten: Rand glimmt
    Item {
        anchors.fill: parent; visible: nav.on && App.clock.low; opacity: 0.5
        SequentialAnimation on opacity { running: nav.on && App.clock.low && Theme.moving; loops: Animation.Infinite; NumberAnimation { from: 0.25; to: 0.8; duration: 900; easing.type: Easing.InOutSine } NumberAnimation { to: 0.25; duration: 900; easing.type: Easing.InOutSine } }
        Repeater { model: 4; Rectangle { required property int index; readonly property bool h: index < 2; width: h ? parent.width : 60; height: h ? 60 : parent.height; x: index === 3 ? parent.width - 60 : 0; y: index === 1 ? parent.height - 60 : 0
            gradient: Gradient { orientation: h ? Gradient.Vertical : Gradient.Horizontal; GradientStop { position: index % 2 ? 1 : 0; color: "#90ff453a" } GradientStop { position: index % 2 ? 0 : 1; color: "#00ff453a" } } } }
    }
    Moments { id: moments; objectName: "moments"; anchors.fill: parent; z: 97 }
    // Kachel wächst zur Karte und zurück
    Rectangle {
        id: morph
        property rect from: Qt.rect(0, 0, 0, 0)
        property color tint: Theme.accent
        readonly property color dim: Theme.dark ? "#1c1c1e" : "#e9e9ef"
        color: Qt.rgba(tint.r + (dim.r - tint.r) * k, tint.g + (dim.g - tint.g) * k, tint.b + (dim.b - tint.b) * k, 1)
        property string icon
        property string name
        property string id
        property real k: 0
        visible: false; z: 96
        x: from.x * (1 - k); y: from.y * (1 - k); width: from.width + (win.width - from.width) * k; height: from.height + (win.height - from.height) * k; radius: 22 * (1 - k)
        Column { anchors.centerIn: parent; spacing: 14; scale: 0.6 + 0.6 * morph.k; Icon { name: morph.icon || "map"; color: morph.k > 0.6 ? morph.tint : "#ffffff"; size: 54; anchors.horizontalCenter: parent.horizontalCenter } Txt { text: morph.name; size: 34; weight: Font.Bold; color: morph.k > 0.6 ? Theme.label : "#ffffff"; anchors.horizontalCenter: parent.horizontalCenter } }
        SequentialAnimation { id: grow; PropertyAction { target: morph; properties: "opacity,visible"; value: true } NumberAnimation { target: morph; property: "k"; from: 0; to: 1; duration: 420; easing.type: Easing.InOutCubic } ScriptAction { script: App.selectMap(morph.id) } PauseAnimation { duration: 180 } NumberAnimation { target: morph; property: "opacity"; to: 0; duration: 380 } PropertyAction { target: morph; property: "visible"; value: false } }
        SequentialAnimation { id: shrink; PropertyAction { target: morph; property: "k"; value: 1 } PropertyAction { target: morph; property: "visible"; value: true } NumberAnimation { target: morph; property: "opacity"; from: 0; to: 1; duration: 160 } ScriptAction { script: App.selectMap("") } NumberAnimation { target: morph; property: "k"; from: 1; to: 0; duration: 400; easing.type: Easing.InOutCubic } NumberAnimation { target: morph; property: "opacity"; to: 0; duration: 180 } PropertyAction { target: morph; property: "visible"; value: false } }
    }
    // Hell/Dunkel breitet sich kreisförmig aus
    Item {
        id: wipe
        property real t: 1
        property point at: Qt.point(win.width - 60, 40)
        property var shotRef: null
        anchors.fill: parent; z: 98; visible: t < 1
        Image { id: old; anchors.fill: parent; visible: false; layer.enabled: true }
        Item { id: hole; anchors.fill: parent; visible: false; layer.enabled: true; Rectangle { readonly property real r: Math.hypot(win.width, win.height) * wipe.t; x: wipe.at.x - r; y: wipe.at.y - r; width: 2 * r; height: 2 * r; radius: r; color: "#ffffff" } }
        MultiEffect { anchors.fill: parent; source: old; maskEnabled: wipe.visible; maskSource: hole; maskInverted: true; maskThresholdMin: 0.5; maskSpreadAtMin: 0.2 }
        NumberAnimation { id: wa; target: wipe; property: "t"; from: 0; to: 1; duration: 620; easing.type: Easing.InOutCubic; onFinished: { old.source = ""; wipe.shotRef = null } }
        function go(mode, item) {
            if (!Theme.lively || wa.running) { App.setTheme(mode); return }
            at = item ? item.mapToItem(null, item.width / 2, item.height / 2) : Qt.point(win.width / 2, win.height / 2)
            win.contentItem.grabToImage(r => { shotRef = r; old.source = r.url; t = 0; App.setTheme(mode); wa.restart() })
        }
    }
    function setTheme(mode, item) { wipe.go(mode, item) }
    Splash { id: splash; objectName: "splash"; anchors.fill: parent; z: 200; targetSize: 68; target: { picker.width; const q = picker.logo.mapToItem(null, 34, 34); return App.ready ? Qt.point(q.x, q.y) : Qt.point(width / 2, height / 2 - 60) } onFinished: picker.entered() }

    Rectangle {
        id: toast
        function show(m) { tt.text = m; opacity = 1; tm2.restart() }
        opacity: 0; visible: opacity > 0; z: 99
        width: tt.width + 36; height: 42; radius: 21; color: Theme.dark ? "#f03a3a3f" : "#f0303034"
        x: win.hasMap ? side.x + side.width + (parent.width - side.x - side.width - width) / 2 : (parent.width - width) / 2
        y: 76
        Behavior on opacity { NumberAnimation { duration: 200 } }
        Txt { id: tt; anchors.centerIn: parent; color: "#ffffff"; weight: Font.Medium }
        Timer { id: tm2; interval: 3200; onTriggered: toast.opacity = 0 }
    }
}
