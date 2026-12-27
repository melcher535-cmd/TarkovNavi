import QtQuick
import QtQuick.Controls.Basic
import "."

Popover {
    id: p
    width: 400; padding: 18
    property string page: "general"
    component Line: Item { property string label; property string sub; default property alias c: slot.data; width: p.availableWidth; height: sub ? 52 : 44
        Column { anchors.verticalCenter: parent.verticalCenter; width: parent.width - slot.childrenRect.width - 12; spacing: 2; Txt { text: parent.parent.label; weight: Font.Medium; width: parent.width; wrapMode: Text.WordWrap } Txt { visible: text; text: parent.parent.sub; size: 11; color: Theme.secondary; width: parent.width; wrapMode: Text.WordWrap } }
        Item { id: slot; height: childrenRect.height; width: childrenRect.width; anchors { right: parent.right; verticalCenter: parent.verticalCenter } } }
    height: Math.min(body.height + 2 * padding, (Overlay.overlay ? Overlay.overlay.height : 900) - 28)
    contentItem: Flickable {
    contentHeight: body.height; clip: true; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
    Column {
        id: body
        width: p.availableWidth; spacing: 4
        Txt { text: App.t.settings; size: 19; weight: Font.Bold; bottomPadding: 6 }
        Segmented { width: parent.width; value: p.page; onPicked: k => p.page = k; options: [{ key: "general", text: App.t.general }, { key: "game", text: App.t.game }, { key: "look", text: App.t.look }, { key: "extras", text: App.t.extras }] }
        Item { width: 1; height: 4 }

        Line { visible: p.page === "general"; label: App.t.appearance; Segmented { width: 200; value: App.themeMode; onPicked: k => App.setTheme(k); options: [{ key: "auto", text: App.t.auto }, { key: "light", text: App.t.light }, { key: "dark", text: App.t.dark }] } }
        Line { visible: p.page === "general"; label: App.t.language; Segmented { width: 170; value: App.lang; onPicked: k => App.setLang(k); options: [{ key: "de", text: "Deutsch" }, { key: "en", text: "English" }] } }
        Line { visible: p.page === "general"; label: App.t.faction; Segmented { width: 150; value: App.faction; onPicked: k => App.setFaction(k); options: [{ key: "BEAR", text: "BEAR" }, { key: "USEC", text: "USEC" }] } }
        Line { visible: p.page === "general"; label: App.t.gameMode; Segmented { width: 250; value: App.gameMode; onPicked: k => App.setGameMode(k); options: [{ key: "pvp", text: "PvP" }, { key: "pve", text: "PvE" }, { key: "season", text: App.t.modeSeason }, { key: "spt", text: "SPT" }] } }
        Line { visible: p.page === "general"; height: 74; label: App.t.clockSet; sub: App.clock.a + " / " + App.clock.b + " · " + App.t.clockSub; Stepper { value: App.clockShift; from: -11; to: 12; suffix: " h"; onMoved: v => App.setClockShift(v) } }
        Line { visible: p.page === "general"; label: App.t.data; sub: App.loading ? App.t.loading + " " + Math.round(App.progress * 100) + " %" : App.t.updated + " " + App.updated; Btn { text: App.t.refresh; icon: "refresh-cw"; enabled: !App.loading; onClicked: App.refresh() } }
        Line { visible: p.page === "general"; label: App.t.updateApp; sub: "Version " + App.version; Row { spacing: 10; Btn { text: App.t.updateNow; anchors.verticalCenter: parent.verticalCenter; onClicked: App.checkUpdate(true) } Toggle { anchors.verticalCenter: parent.verticalCenter; on: App.updateCheck; onToggled: App.toggleUpdateCheck() } } }
        UpdatePill { visible: p.page === "general" && d.state !== "" }

        Item {
            visible: p.page === "game"; width: parent.width; height: 40
            Txt { text: App.t.gameLink; weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
            Row { spacing: 6; anchors { right: parent.right; verticalCenter: parent.verticalCenter } Rectangle { width: 8; height: 8; radius: 4; color: App.logsFound ? Theme.green : Theme.orange; anchors.verticalCenter: parent.verticalCenter } Txt { text: App.logsFound ? App.t.gameFound : App.t.gameMissing; size: 12; color: Theme.secondary } }
        }
        Txt { visible: p.page === "game"; text: App.t.gameLinkSub; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.2 }
        Repeater {
            model: p.page === "game" ? App.gameSources : []
            Rectangle {
                id: src
                required property var modelData
                readonly property color tint: modelData.spt ? Theme.purple : Theme.green
                width: p.availableWidth; height: 54; radius: 14; color: Theme.fill; border.width: modelData.now ? 1.6 : 0; border.color: tint; opacity: modelData.on ? 1 : 0.55
                Tag { id: kind; x: 12; anchors.verticalCenter: parent.verticalCenter; width: 44; text: src.modelData.spt ? "SPT" : App.t.sourceLive; tint: src.tint }
                Column {
                    anchors { left: kind.right; leftMargin: 11; right: tg.left; rightMargin: 10; verticalCenter: parent.verticalCenter } spacing: 2
                    Txt { text: src.modelData.root; weight: Font.Medium; size: 12; width: parent.width; elide: Text.ElideMiddle }
                    Txt { text: (src.modelData.now ? App.t.sourceNow + " · " : "") + (src.modelData.last ? App.t.sourceLast + " " + src.modelData.last : App.t.sourceNever); size: 11; color: src.modelData.now ? src.tint : Theme.secondary; weight: src.modelData.now ? Font.DemiBold : Font.Normal; width: parent.width; elide: Text.ElideRight }
                }
                Toggle { id: tg; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } on: src.modelData.on; onToggled: App.toggleSource(src.modelData.path) }
            }
        }
        Txt { visible: p.page === "game" && App.gameSources.length > 0; text: App.t.sourceSub; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.2 }
        Btn { visible: p.page === "game"; text: App.t.sourceAdd; icon: "folder-input"; onClicked: App.pickSource() }
        Line { visible: p.page === "game"; label: App.t.autoMode; sub: App.t.autoModeSub; Toggle { on: App.autoMode; onToggled: App.toggleOption("autoMode") } }
        Line { visible: p.page === "game"; label: App.t.autoMap; Toggle { on: App.autoMap; onToggled: App.toggleOption("autoMap") } }
        Line { visible: p.page === "game"; label: App.t.autoQuest; Toggle { on: App.autoQuest; onToggled: App.toggleOption("autoQuest") } }
        Line { visible: p.page === "game"; label: App.t.hotkey; Toggle { on: App.hotkey; onToggled: App.setHotkey(!App.hotkey) } }
        Rectangle { visible: p.page === "game" && App.spt.found; width: parent.width; height: 1; color: Theme.separator }
        Line { visible: p.page === "game" && App.spt.found; label: App.t.sptPlugin; sub: App.spt.on ? App.t.sptOn : App.spt.plugin === "ok" ? App.t.sptOk + " · " + App.t.sptOff : App.spt.plugin === "old" ? App.t.sptOld : App.t.sptPluginSub
            Btn { visible: App.spt.plugin !== "ok"; text: App.spt.plugin === "old" ? App.t.modGet : App.t.install; icon: "compass"; onClicked: App.installSpt() } }
        Txt { visible: p.page === "game" && App.spt.found; text: App.t.sptKeys + (App.spt.learned ? " " + App.spt.learned + " " + App.t.sptLearned + "." : ""); size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.2 }
        Line { visible: p.page === "game" && App.spt.found; label: App.t.sptLink; sub: App.t.sptLinkSub; Toggle { on: App.spt.link; onToggled: App.toggleSpt("sptLink") } }
        Line { visible: p.page === "game" && App.spt.found; label: App.t.sptAuto; Toggle { on: App.spt.auto; onToggled: App.toggleSpt("sptAuto") } }
        Row { visible: p.page === "game" && App.logsFound > 0; spacing: 8; Btn { text: App.t.importLogs; icon: "folder-input"; onClicked: App.importLogs(false) } Btn { text: App.t.importOld; style: "plain"; onClicked: App.importLogs(true) } }

        Line { visible: p.page === "look"; label: App.t.motion; Segmented { width: 220; value: App.motion; onPicked: k => App.setLook("motion", k); options: [{ key: "full", text: App.t.mFull }, { key: "reduced", text: App.t.mReduced }, { key: "off", text: App.t.mOff }] } }
        Line { visible: p.page === "look"; label: App.t.splash; Toggle { on: App.splash; onToggled: App.toggleLook("splash") } }
        Line { visible: p.page === "look"; label: App.t.sounds; Toggle { on: App.sounds; onToggled: App.toggleLook("sounds") } }
        Line { visible: p.page === "look"; label: App.t.accent; Row { spacing: 7; Repeater { model: ["blue", "teal", "green", "orange", "red", "pink", "purple"]; Rectangle { required property string modelData; width: 26; height: 26; radius: 13; color: Theme.accents[modelData][Theme.dark ? 0 : 1]; border.width: App.accent === modelData ? 3 : 0; border.color: Theme.label; scale: ah.hovered ? 1.15 : 1; Behavior on scale { NumberAnimation { duration: 140 } } HoverHandler { id: ah; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: App.setLook("accent", parent.modelData) } } } } }
        Txt { visible: p.page === "look"; text: App.t.mapStyle; weight: Font.Medium; topPadding: 4 }
        Row { visible: p.page === "look"; spacing: 8; bottomPadding: 6; Repeater { model: [{ k: "auto", t: App.t.sAuto, a: Theme.dark ? "#25392d" : "#bfe0b4", b: Theme.dark ? "#5d616a" : "#b4b9c4" }, { k: "blueprint", t: App.t.sBlueprint, a: "#12355f", b: "#6ea5da" }, { k: "night", t: App.t.sNight, a: "#0c200e", b: "#3f9a45" }, { k: "paper", t: App.t.sPaper, a: "#ebe0c2", b: "#a58a63" }, { k: "satellite", t: App.t.sSatellite, a: "#3a3a2c", b: "#77705a" }]
            Column { id: ms; required property var modelData; spacing: 4; Rectangle { width: 65; height: 48; radius: 13; color: ms.modelData.a; border.width: App.mapStyle === ms.modelData.k ? 3 : 1; border.color: App.mapStyle === ms.modelData.k ? Theme.accent : Theme.separator; Rectangle { x: 13; y: 12; width: 17; height: 12; color: ms.modelData.b } Rectangle { x: 36; y: 22; width: 15; height: 16; color: ms.modelData.b } TapHandler { onTapped: App.setLook("mapStyle", ms.modelData.k) } HoverHandler { cursorShape: Qt.PointingHandCursor } } Txt { text: ms.modelData.t; size: 10; color: Theme.secondary; anchors.horizontalCenter: parent.horizontalCenter } } } }

        Line { visible: p.page === "extras"; label: App.t.voice; sub: App.t.voiceSub; Toggle { on: App.voice; onToggled: App.toggleVoice() } }
        Segmented { visible: p.page === "extras" && App.voice; width: parent.width; value: App.voiceVol < 55 ? "40" : App.voiceVol < 90 ? "75" : "100"; onPicked: k => App.setVoiceVol(Number(k)); options: [{ key: "40", text: App.t.quiet }, { key: "75", text: App.t.medium }, { key: "100", text: App.t.loud }] }
        Line { visible: p.page === "extras"; label: App.t.priceKey; Segmented { width: 250; value: App.priceKey; onPicked: k => App.setPriceKey(k); options: [{ key: "", text: App.t.off }].concat(["f6", "f7", "f8", "f9", "f10"].map(k => ({ key: k, text: k.toUpperCase() }))) } }
        Txt { visible: p.page === "extras"; text: App.t.priceKeySub; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.2; bottomPadding: 4 }
        Line { visible: p.page === "extras"; label: App.t.deck; sub: App.t.deckSub; Btn { text: App.t.install; icon: "download"; onClicked: App.installDeckPlugin() } }
        Line { visible: p.page === "extras"; label: App.t.phone; sub: App.t.phoneHint; Toggle { on: App.phone.on; onToggled: App.togglePhone() } }

        Line { visible: p.page === "extras"; label: App.t.backup; sub: App.t.backupSub; Row { spacing: 6; Btn { text: App.t.backupSave; icon: "save"; size: 12; onClicked: App.exportBackup() } Btn { text: App.t.backupLoad; size: 12; onClicked: App.importBackup() } } }
        Line { visible: p.page === "extras"; label: App.t.discord; sub: App.discordInfo.error || App.t.discordSub; Toggle { on: App.discordInfo.on; onToggled: App.toggleDiscord() } }
        Row { visible: p.page === "extras" && App.discordInfo.on; spacing: 8
            Rectangle { width: 220; height: 32; radius: 16; color: Theme.fill; border.width: App.discordInfo.id ? 1.5 : 0; border.color: Theme.green; TextInput { id: dc; anchors { fill: parent; leftMargin: 14; rightMargin: 14 } verticalAlignment: TextInput.AlignVCenter; text: App.discordInfo.id; color: Theme.label; font.family: Theme.font; font.pixelSize: 13; clip: true; maximumLength: 22; selectByMouse: true; validator: RegularExpressionValidator { regularExpression: /\d*/ } onTextEdited: App.setDiscordId(text) } Txt { visible: !dc.text; x: 14; anchors.verticalCenter: parent.verticalCenter; text: App.t.discordId; color: Theme.secondary } }
            Btn { text: App.t.discordHow; icon: "external-link"; size: 12; onClicked: App.openUrl("https://discord.com/developers/applications") } }

        Rectangle { width: parent.width; height: 1; color: Theme.separator }
        Txt { text: App.t.sources; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.2; topPadding: 8 }
        Txt { text: "Tarkov Navi " + App.version + " · © by Deadcliff"; size: 11; color: Theme.tertiary; topPadding: 4 }
    }
    }
}
