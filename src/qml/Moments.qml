import QtQuick
import "."

// Kurze Einblendungen für erledigte Quests und Erfolge, Zusammenfassung am Raid-Ende.
Item {
    id: m
    property var queue: []
    property var now: null
    property var end: null
    function next() { if (!now && queue.length) { now = queue[0]; queue = queue.slice(1); show.restart(); if (now.big || now.icon) confetti.fire() } }
    Connections {
        target: App
        function onMoment(kind, d) {
            if (kind === "quest" || kind === "achievement") { m.queue = m.queue.concat([d]); m.next() }
            else if (kind === "raidEnd") { m.end = d; count.restart(); confetti2.shots = 0 }
        }
    }
    Confetti { id: confetti; x: parent.width - 220; y: 150; width: 1; height: 1 }

    Rectangle {
        id: card
        property real slide: 0
        visible: m.now !== null; width: 330; height: cc.height + 32; radius: 22; color: Theme.popover; border.width: 1; border.color: Theme.dark ? "#30ffffff" : "#18000000"
        x: parent.width - (width + 18) * slide; y: 76; opacity: slide
        SequentialAnimation {
            id: show
            NumberAnimation { target: card; property: "slide"; from: 0; to: 1; duration: Theme.moving ? 480 : 0; easing.type: Easing.OutBack; easing.overshoot: 1.1 }
            PauseAnimation { duration: 4600 }
            NumberAnimation { target: card; property: "slide"; to: 0; duration: Theme.moving ? 300 : 0; easing.type: Easing.InCubic }
            ScriptAction { script: { m.now = null; m.next() } }
        }
        Column {
            id: cc
            x: 16; y: 16; width: parent.width - 32; spacing: 12
            Row {
                spacing: 13
                Rectangle {
                    width: 46; height: 46; radius: 23; color: m.now && m.now.icon ? Theme.orange : Theme.green
                    Icon { anchors.centerIn: parent; name: m.now && m.now.icon ? m.now.icon : "check"; color: "#ffffff"; size: 24
                        SequentialAnimation on scale { running: card.visible && Theme.moving; NumberAnimation { from: 0; to: 1; duration: 520; easing.type: Easing.OutBack; easing.overshoot: 3 } } }
                }
                Column {
                    width: cc.width - 60; anchors.verticalCenter: parent.verticalCenter; spacing: 2
                    Txt { text: m.now ? (m.now.icon ? App.t.unlocked : App.t.questDone) : ""; size: 11; weight: Font.DemiBold; color: Theme.secondary }
                    Txt { text: m.now ? (m.now.title || m.now.name) : ""; size: 16; weight: Font.Bold; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                    Txt { visible: text; text: m.now ? (m.now.sub || m.now.trader || "") : ""; size: 12; color: Theme.secondary; width: parent.width; elide: Text.ElideRight }
                }
            }
            Column {
                visible: m.now !== null && (m.now.new || []).length > 0; width: parent.width; spacing: 6
                Txt { text: App.t.newly; size: 11; weight: Font.DemiBold; color: Theme.accent }
                Repeater { model: m.now ? m.now.new || [] : []; Row { required property string modelData; spacing: 8; Icon { name: "sparkles"; size: 13; color: Theme.accent } Txt { text: parent.modelData; width: cc.width - 24; elide: Text.ElideRight; weight: Font.Medium } } }
                Txt { visible: m.now !== null && m.now.more > 0; text: m.now ? "+" + m.now.more + " " + App.t.andMore : ""; size: 11; color: Theme.secondary }
            }
        }
        TapHandler { onTapped: { show.stop(); card.slide = 0; m.now = null; m.next() } }
    }

    // Raid-Ende
    Rectangle { anchors.fill: parent; visible: opacity > 0; opacity: m.end ? 0.55 : 0; color: "#000000"; Behavior on opacity { NumberAnimation { duration: 260 } } MouseArea { anchors.fill: parent; enabled: !!m.end; hoverEnabled: true; onWheel: w => w.accepted = true } }
    Rectangle {
        id: sheet
        readonly property var d: m.end || ({})
        property real k: 0
        property string mark: ""
        visible: !!m.end; anchors.centerIn: parent; width: 460; height: sc.height + 52; radius: 30; color: Theme.popover; border.width: 1; border.color: Theme.dark ? "#30ffffff" : "#18000000"
        scale: visible ? 1 : 0.9
        Behavior on scale { enabled: Theme.moving; NumberAnimation { duration: 420; easing.type: Easing.OutBack } }
        onDChanged: mark = ""
        NumberAnimation { id: count; target: sheet; property: "k"; from: 0; to: 1; duration: Theme.moving ? 1300 : 0; easing.type: Easing.OutCubic }
        component Big: Column { property string v; property string l; width: 92; spacing: 2; Txt { text: parent.v; size: 27; weight: Font.Bold; anchors.horizontalCenter: parent.horizontalCenter; font.features: { "tnum": 1 } } Txt { text: parent.l; size: 11; color: Theme.secondary; anchors.horizontalCenter: parent.horizontalCenter } }
        Column {
            id: sc
            x: 26; y: 26; width: parent.width - 52; spacing: 22
            Column { spacing: 3; anchors.horizontalCenter: parent.horizontalCenter
                Txt { text: App.t.raidEnded; size: 13; weight: Font.DemiBold; color: Theme.secondary; anchors.horizontalCenter: parent.horizontalCenter }
                Txt { text: sheet.d.map || ""; size: 30; weight: Font.Bold; anchors.horizontalCenter: parent.horizontalCenter } }
            Row { anchors.horizontalCenter: parent.horizontalCenter; spacing: 8
                Big { v: Math.round((sheet.d.minutes || 0) * sheet.k); l: App.t.minutes } Big { v: Math.round((sheet.d.stops || 0) * sheet.k); l: App.t.stops } Big { v: Math.round((sheet.d.quests || 0) * sheet.k); l: App.t.quests }
                Big { visible: (sheet.d.metres || 0) > 0; v: ((sheet.d.metres || 0) * sheet.k / 1000).toFixed(1).replace(".", App.lang === "de" ? "," : "."); l: "km " + App.t.walked } }
            Column { width: parent.width; spacing: 10
                Txt { text: App.t.howWas; weight: Font.DemiBold; anchors.horizontalCenter: parent.horizontalCenter }
                Row { spacing: 10; anchors.horizontalCenter: parent.horizontalCenter
                    Repeater { model: [{ k: "ok", i: "check", c: Theme.green, t: App.t.survived }, { k: "run", i: "footprints", c: Theme.orange, t: App.t.runthrough }, { k: "dead", i: "skull", c: Theme.red, t: App.t.died }]
                        Btn { required property var modelData; text: modelData.t; icon: modelData.i; tint: modelData.c; active: sheet.mark === modelData.k; implicitHeight: 40; onClicked: { sheet.mark = sheet.mark === modelData.k ? "" : modelData.k; App.markRaid(sheet.d.id, modelData.k); if (sheet.mark === "ok") confetti2.fire() } } } } }
            Btn { text: App.t.close; style: "filled"; implicitHeight: 42; size: 14; width: parent.width; onClicked: m.end = null }
        }
        Confetti { id: confetti2; anchors.centerIn: parent; width: 1; height: 1 }
    }
}
