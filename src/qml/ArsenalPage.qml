import QtQuick
import QtQuick.Controls.Basic
import "."

Item {
    id: p
    property string tab: "build"
    readonly property color card: Theme.dark ? "#29292d" : "#ffffff"
    readonly property var g: Guns.gun
    readonly property var cmp: Guns.compare
    readonly property bool open: g.id !== undefined
    onVisibleChanged: if (visible) { Guns.load(); icons.restart() }
    Connections { target: Guns; enabled: p.visible; function onChanged() { icons.restart() } function onListChanged() { icons.restart() } function onPartsChanged() { icons.restart() } }
    Timer { id: icons; interval: 200; onTriggered: { Guns.loadGunIcons(); Guns.loadPartIcons() } }

    component Pic: Rectangle { property string src; property int pad: 4; radius: 12; color: Theme.dark ? "#3a3a40" : "#ececf1"
        Image { id: im; anchors.fill: parent; anchors.margins: parent.pad; source: parent.src; asynchronous: true; fillMode: Image.PreserveAspectFit; mipmap: true }
        Icon { visible: im.status !== Image.Ready; anchors.centerIn: parent; name: "crosshair"; color: Theme.tertiary; size: 20 } }
    component Meter: Column {
        id: mt
        property string label
        property string value
        property real f: 0
        property real ghost: -1
        property color tint: Theme.accent
        property string delta
        property bool better: true
        spacing: 6
        Item { width: parent.width; height: 20; Txt { text: mt.label; color: Theme.secondary; size: 12; anchors.verticalCenter: parent.verticalCenter }
            Row { anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 7; Txt { visible: !!mt.delta; text: mt.delta; size: 12; weight: Font.DemiBold; color: mt.better ? Theme.green : Theme.red; anchors.verticalCenter: parent.verticalCenter } Txt { text: mt.value; size: 16; weight: Font.Bold; font.features: { "tnum": 1 } } } }
        Rectangle { width: parent.width; height: 8; radius: 4; color: Theme.fill
            Rectangle { height: 8; radius: 4; color: mt.tint; width: parent.width * Math.max(0.01, Math.min(1, mt.f)); Behavior on width { NumberAnimation { duration: Theme.moving ? 550 : 0; easing.type: Easing.OutCubic } } }
            Rectangle { visible: mt.ghost >= 0; width: 3; height: 14; y: -3; radius: 1.5; color: Theme.label; x: parent.width * Math.min(1, mt.ghost) - 1.5 } }
    }

    Row {
        id: head
        spacing: 10; width: parent.width
        Btn { visible: p.open && p.tab === "build"; icon: "chevron-left"; onClicked: Guns.close() }
        Segmented { width: 740; value: p.tab; onPicked: k => p.tab = k; options: [{ key: "build", text: App.t.gunBuild }, { key: "saved", text: App.t.gunSavedTab }, { key: "smith", text: App.t.gunSmith }, { key: "ammo", text: App.t.gunAmmo }, { key: "shots", text: App.t.gunShots }, { key: "outfit", text: App.t.gunOutfit }, { key: "bosses", text: App.t.gunBosses }] }
        Btn { visible: p.tab === "build" || p.tab === "saved"; text: App.t.gunPaste; icon: "clipboard-paste"; onClicked: { Guns.paste(); p.tab = "build" } }
    }
    Txt { visible: !Guns.ready; anchors.centerIn: parent; text: App.t.loading; color: Theme.secondary }

    Loader {
        active: Guns.ready && ["shots", "outfit", "bosses"].includes(p.tab) && p.visible
        anchors { top: head.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: parent.bottom; rightMargin: p.tab === "bosses" ? -12 : 0 }
        sourceComponent: p.tab === "shots" ? shotsC : p.tab === "outfit" ? outfitC : bossC
        Component { id: shotsC; ShotPage {} }
        Component { id: outfitC; OutfitPage { onBuild: g => { Guns.pick(g); p.tab = "build" } } }
        Component { id: bossC; BossPage {} }
    }

    // ---------- Waffe wählen ----------
    Item {
        visible: Guns.ready && p.tab === "build" && !p.open
        anchors { top: head.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: parent.bottom }
        Row { id: gr; spacing: 6; width: parent.width - 240; Repeater { model: Guns.groups; Btn { required property var modelData; text: modelData.text; size: 12; implicitHeight: 30; active: Guns.group === modelData.key && !gs.text; onClicked: { gs.text = ""; Guns.setGroup(modelData.key) } } } }
        SearchField { id: gs; width: 210; anchors.right: parent.right; placeholder: App.t.gunSearch; onTextChanged: Guns.setGunQuery(text) }
        GridView {
            id: gl
            anchors { top: gs.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: parent.bottom; rightMargin: -12 }
            clip: true; model: Guns.gunModel; cellWidth: Math.floor((width - 12) / 4); cellHeight: 138; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
            delegate: Item {
                id: gd
                required property var row
                width: gl.cellWidth; height: gl.cellHeight
                Rectangle {
                    anchors { fill: parent; rightMargin: 12; bottomMargin: 12 } radius: 20; color: gh.hovered ? (Theme.dark ? "#333338" : "#f7f7fa") : p.card; border.width: 1; border.color: Theme.separator; scale: gh.hovered ? 1.02 : 1
                    Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                    Rectangle { x: 8; y: 8; width: parent.width - 16; height: 72; radius: 14; visible: gi.status === Image.Ready; gradient: Gradient { GradientStop { position: 0; color: Theme.dark ? "#5a5a63" : "#f3f3f7" } GradientStop { position: 1; color: Theme.dark ? "#3a3a41" : "#e6e6ec" } } }
                    Image { id: gi; x: 16; y: 12; width: parent.width - 32; height: 64; source: gd.row.icon; fillMode: Image.PreserveAspectFit; mipmap: true; asynchronous: true }
                    Icon { visible: gi.status !== Image.Ready; x: parent.width / 2 - 14; y: 30; name: "crosshair"; size: 28; color: Theme.tertiary }
                    Txt { x: 16; y: 82; text: gd.row.name; size: 15; weight: Font.DemiBold; width: parent.width - 32; elide: Text.ElideRight }
                    Txt { x: 16; y: 102; text: gd.row.cal; size: 11; color: Theme.secondary }
                    HoverHandler { id: gh; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: Guns.pick(gd.row.id) }
                }
            }
        }
    }

    // ---------- Bauen ----------
    Item {
        id: bench
        visible: Guns.ready && p.tab === "build" && p.open
        anchors { top: head.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: parent.bottom }
        // links: Werte und Suche nach dem besten Setup
        Flickable {
            id: left
            width: 340; height: parent.height; contentHeight: lc.height + 10; clip: true; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
            Column {
                id: lc
                width: 328; spacing: 12
                Rectangle {
                    width: parent.width; height: vc.height + 32; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator
                    Column {
                        id: vc
                        x: 18; y: 16; width: parent.width - 36; spacing: 13
                        Rectangle { visible: !!p.g.icon; width: parent.width; height: 96; radius: 16; gradient: Gradient { GradientStop { position: 0; color: Theme.dark ? "#5a5a63" : "#f3f3f7" } GradientStop { position: 1; color: Theme.dark ? "#3a3a41" : "#e6e6ec" } } Image { anchors.fill: parent; anchors.margins: 8; source: p.g.icon || ""; fillMode: Image.PreserveAspectFit; mipmap: true; asynchronous: true } }
                        Column { width: parent.width; spacing: 1; Txt { text: p.g.name || ""; size: 20; weight: Font.Bold } Txt { text: (p.g.cal || "") + " · " + (p.g.rpm || 0) + " rpm" + (p.g.cap ? " · " + p.g.cap + "×" : ""); size: 12; color: Theme.secondary } }
                        Meter { width: parent.width; label: App.t.gErgo; value: p.g.ergo || 0; f: (p.g.ergo || 0) / 100; tint: Theme.green; ghost: p.cmp.ergo !== undefined ? p.cmp.ergo / 100 : -1; readonly property real dd: (p.g.ergo || 0) - (p.cmp.ergo || 0); delta: p.cmp.ergo !== undefined && dd ? (dd > 0 ? "+" : "") + Math.round(dd * 10) / 10 : ""; better: dd > 0 }
                        Meter { width: parent.width; label: App.t.gunVert + " · " + App.t.gunHor + " " + (p.g.rh || 0); value: p.g.rv || 0; f: (p.g.rv || 0) / Math.max(1, p.g.baseRecoil || 1); tint: Theme.orange; ghost: p.cmp.rv !== undefined ? p.cmp.rv / Math.max(1, p.g.baseRecoil || 1) : -1; readonly property real dd: (p.g.rv || 0) - (p.cmp.rv || 0); delta: p.cmp.rv !== undefined && dd ? (dd > 0 ? "+" : "") + dd : ""; better: dd < 0 }
                        Item { width: parent.width; height: 20; Txt { text: App.t.gunWeight; size: 12; color: Theme.secondary } Txt { anchors.right: parent.right; text: (p.cmp.weight !== undefined ? p.cmp.weight.toFixed(2) + " → " : "") + (p.g.weight || 0).toFixed(2) + " kg"; weight: Font.DemiBold } }
                        Item { width: parent.width; height: 20; Txt { text: App.t.gunPrice; size: 12; color: Theme.secondary } Txt { anchors.right: parent.right; text: (p.cmp.price ? p.cmp.price + " → " : "") + (p.g.price || ""); weight: Font.DemiBold } }
                        Txt { visible: (p.g.gaps || 0) > 0; text: p.g.gaps + "× " + App.t.gunGaps; size: 11; color: Theme.orange }
                        Txt { visible: (p.g.conflicts || []).length > 0; text: App.t.gunClash + ": " + (p.g.conflicts || []).join(", "); size: 11; weight: Font.DemiBold; color: Theme.red; width: parent.width; wrapMode: Text.WordWrap }
                        Txt { visible: !!p.g.note; text: p.g.note || ""; size: 11; color: Theme.accent; width: parent.width; wrapMode: Text.WordWrap }
                        Flow { width: parent.width; spacing: 6
                            Btn { text: App.t.gunStock; size: 12; implicitHeight: 28; onClicked: Guns.standard() }
                            Btn { text: App.t.gunStrip; size: 12; implicitHeight: 28; onClicked: Guns.strip() }
                            Btn { text: p.cmp.price ? App.t.gunUnpin : App.t.gunPin; size: 12; implicitHeight: 28; active: !!p.cmp.price; onClicked: Guns.pin() }
                            Btn { text: App.t.gunSave; icon: "save"; size: 12; implicitHeight: 28; onClicked: Guns.save("") }
                            Btn { text: App.t.gunShare; icon: "share-2"; size: 12; implicitHeight: 28; onClicked: Guns.share() } }
                    }
                }
                Rectangle {
                    width: parent.width; height: oc.height + 32; radius: 22; border.width: 1; border.color: Theme.separator
                    gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Theme.dark ? "#1f3350" : "#dcebff" } GradientStop { position: 1; color: Theme.dark ? "#33244a" : "#f0e4ff" } }
                    Column {
                        id: oc
                        readonly property var o: Guns.options
                        x: 18; y: 16; width: parent.width - 36; spacing: 11
                        component Opt: Item { property string l; default property alias c: os.data; width: oc.width; height: 32; Txt { text: parent.l; size: 12; weight: Font.Medium; anchors.verticalCenter: parent.verticalCenter } Item { id: os; anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: childrenRect.width; height: childrenRect.height } }
                        Txt { text: App.t.gunFind; size: 16; weight: Font.Bold }
                        Repeater {
                            model: Guns.results
                            Rectangle {
                                id: rs
                                required property var modelData
                                width: oc.width; height: 48; radius: 14; color: modelData.on ? Theme.popover : Theme.glass; border.width: modelData.on ? 2 : 0; border.color: Theme.accent
                                Tag { id: rt; x: 10; anchors.verticalCenter: parent.verticalCenter; text: rs.modelData.n === 0 ? App.t.gunBestTag : "−" + rs.modelData.less + " %"; tint: rs.modelData.n === 0 ? Theme.accent : Theme.green }
                                Txt { x: 74; anchors.verticalCenter: parent.verticalCenter; text: rs.modelData.price; weight: Font.DemiBold }
                                Txt { anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } text: "E " + rs.modelData.ergo + " · R " + rs.modelData.rv; size: 12; color: Theme.secondary }
                                HoverHandler { cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: Guns.useResult(rs.modelData.n) }
                            }
                        }
                        Grid { columns: 2; spacing: 6; Repeater { model: [{ k: "balanced", t: App.t.gBalanced }, { k: "recoil", t: App.t.gRecoil }, { k: "ergo", t: App.t.gErgo }, { k: "value", t: App.t.gValue }]; Btn { required property var modelData; width: (oc.width - 6) / 2; text: modelData.t; size: 12; active: oc.o.goal === modelData.k; onClicked: Guns.setOption("goal", modelData.k) } } }
                        Segmented { width: parent.width; value: oc.o.sight || "none"; onPicked: k => Guns.setOption("sight", k === "none" ? "" : k); options: [{ key: "none", text: App.t.sightNone }, { key: "any", text: App.t.sight }, { key: "red", text: App.t.sightRed }, { key: "zoom", text: App.t.sightZoom }] }
                        Opt { l: App.t.quietGun; Toggle { on: oc.o.quiet; onToggled: Guns.setOption("quiet", !oc.o.quiet) } }
                        Opt { l: App.t.magFrom; Row { spacing: 8; Txt { anchors.verticalCenter: parent.verticalCenter; text: oc.o.cap || App.t.noLimit; weight: Font.Bold } Btn { icon: "minus"; implicitHeight: 26; size: 11; onClicked: Guns.setOption("cap", Math.max(0, oc.o.cap - 10)) } Btn { icon: "plus"; implicitHeight: 26; size: 11; onClicked: Guns.setOption("cap", Math.min(100, oc.o.cap + 10)) } } }
                        Opt { l: App.t.ergoFrom; Row { spacing: 8; Txt { anchors.verticalCenter: parent.verticalCenter; text: oc.o.ergo || App.t.noLimit; weight: Font.Bold } Btn { icon: "minus"; implicitHeight: 26; size: 11; onClicked: Guns.setOption("ergo", Math.max(0, oc.o.ergo - 5)) } Btn { icon: "plus"; implicitHeight: 26; size: 11; onClicked: Guns.setOption("ergo", Math.min(95, oc.o.ergo + 5)) } } }
                        Opt { l: App.t.budget; Row { spacing: 8; Txt { anchors.verticalCenter: parent.verticalCenter; text: oc.o.budget ? Math.round(oc.o.budget / 1000) + "k ₽" : App.t.noLimit; weight: Font.Bold } Btn { icon: "minus"; implicitHeight: 26; size: 11; onClicked: Guns.setOption("budget", Math.max(0, oc.o.budget - 25000)) } Btn { icon: "plus"; implicitHeight: 26; size: 11; onClicked: Guns.setOption("budget", oc.o.budget + 25000) } } }
                        Opt { l: App.t.traderLv; Stepper { value: oc.o.trader; from: 1; to: 4; onMoved: v => Guns.setOption("trader", v) } }
                        Opt { l: App.t.flea; Toggle { on: oc.o.flea; onToggled: Guns.setOption("flea", !oc.o.flea) } }
                        Btn { width: parent.width; text: Guns.busy ? "…" : App.t.gunFind; icon: "sparkles"; style: "filled"; implicitHeight: 42; size: 14; enabled: !Guns.busy; onClicked: Guns.optimize() }
                    }
                }
                Txt { text: App.t.gunNote; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap; leftPadding: 6 }
            }
        }
        // Mitte: Slots
        Rectangle {
            id: mid
            x: 354; width: (parent.width - 354 - 14) / 2; height: parent.height; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator; clip: true
            ListView {
                id: sl
                anchors.fill: parent; anchors.margins: 8; clip: true; model: p.g.slots || []; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
                property real keep: 0
                onContentYChanged: if (moving) keep = contentY
                onModelChanged: contentY = Math.min(keep, Math.max(0, contentHeight - height))
                delegate: Rectangle {
                    id: sd
                    required property var modelData
                    width: sl.width; height: 44; radius: 12; color: modelData.on ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.2) : sh.hovered ? Theme.fill : "transparent"
                    Repeater { model: sd.modelData.depth; Rectangle { required property int index; x: 14 + index * 14; width: 1.5; height: 44; color: Theme.fillHover } }
                    Rectangle { x: 10 + sd.modelData.depth * 14; anchors.verticalCenter: parent.verticalCenter; width: 9; height: 9; radius: 5; color: sd.modelData.bad || sd.modelData.need ? Theme.red : sd.modelData.part ? Theme.accent : "transparent"; border.width: sd.modelData.part || sd.modelData.need ? 0 : 1.5; border.color: Theme.tertiary }
                    Column {
                        anchors { left: parent.left; leftMargin: 28 + sd.modelData.depth * 14; right: sv.left; rightMargin: 6; verticalCenter: parent.verticalCenter } spacing: 1
                        Txt { text: sd.modelData.part || (sd.modelData.need ? App.t.gunNeed : App.t.gunEmpty); weight: sd.modelData.part ? Font.DemiBold : Font.Normal; size: 12; color: sd.modelData.bad || sd.modelData.need ? Theme.red : sd.modelData.part ? Theme.label : Theme.tertiary; width: parent.width; elide: Text.ElideRight }
                        Txt { text: sd.modelData.slot; size: 10; color: Theme.secondary }
                    }
                    Row { id: sv; anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } spacing: 8
                        Txt { visible: sd.modelData.e !== 0; text: (sd.modelData.e > 0 ? "+" : "") + sd.modelData.e; size: 11; weight: Font.DemiBold; color: sd.modelData.e > 0 ? Theme.green : Theme.red }
                        Txt { visible: sd.modelData.r !== 0; text: (sd.modelData.r > 0 ? "−" : "+") + Math.abs(sd.modelData.r) + " %"; size: 11; weight: Font.DemiBold; color: sd.modelData.r > 0 ? Theme.orange : Theme.red } }
                    HoverHandler { id: sh; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: Guns.openSlot(sd.modelData.path) }
                }
            }
        }
        // rechts: passende Teile oder Einkaufsliste
        Rectangle {
            x: mid.x + mid.width + 14; width: mid.width; height: parent.height; radius: 22; color: p.card; border.width: 1; border.color: Theme.separator; clip: true
            readonly property bool parts: Guns.slotName !== ""
            Txt { id: rh; x: 18; y: 14; text: parent.parts ? Guns.slotName : App.t.gunShop; size: 15; weight: Font.Bold }
            Txt { visible: !parent.parts; anchors { right: parent.right; rightMargin: 18; baseline: rh.baseline } text: p.g.price || ""; weight: Font.Bold; color: Theme.accent }
            SearchField { visible: parent.parts; width: 170; implicitHeight: 28; anchors { right: parent.right; rightMargin: 12; verticalCenter: rh.verticalCenter } placeholder: App.t.gunParts; onTextChanged: Guns.setPartQuery(text) }
            ListView {
                id: pl
                visible: parent.parts; anchors { fill: parent; topMargin: 46; margins: 8 } clip: true; model: Guns.partModel; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
                delegate: Rectangle {
                    id: pd
                    required property var row
                    width: pl.width; height: 54; radius: 13; color: row.on ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.2) : ph.hovered ? Theme.fill : "transparent"; opacity: row.clash ? 0.5 : 1
                    Pic { x: 6; anchors.verticalCenter: parent.verticalCenter; width: 42; height: 42; src: pd.row.icon }
                    Column { anchors { left: parent.left; leftMargin: 58; right: pv.left; rightMargin: 6; verticalCenter: parent.verticalCenter } spacing: 2
                        Txt { text: pd.row.name; size: 12; weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight }
                        Txt { text: pd.row.clash ? App.t.gunClash : (pd.row.extra ? pd.row.extra + " · " : "") + (pd.row.buy ? pd.row.price + " · " : "") + pd.row.where; size: 11; color: pd.row.clash ? Theme.red : Theme.secondary; width: parent.width; elide: Text.ElideRight } }
                    Column { id: pv; anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } width: 44
                        Txt { anchors.right: parent.right; text: (pd.row.e > 0 ? "+" : "") + pd.row.e; size: 11; weight: Font.DemiBold; color: pd.row.e > 0 ? Theme.green : pd.row.e < 0 ? Theme.red : Theme.tertiary }
                        Txt { anchors.right: parent.right; text: pd.row.r === 0 ? "0 %" : (pd.row.r > 0 ? "−" : "+") + Math.abs(pd.row.r) + " %"; size: 11; weight: Font.DemiBold; color: pd.row.r > 0 ? Theme.orange : pd.row.r < 0 ? Theme.red : Theme.tertiary } }
                    HoverHandler { id: ph; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: Guns.mount(pd.row.id) }
                }
            }
            ListView {
                id: shop
                visible: !parent.parts; anchors { fill: parent; topMargin: 46; margins: 8 } clip: true; model: p.g.shop || []; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
                delegate: Item {
                    id: hd
                    required property var modelData
                    width: shop.width; height: 42
                    Column { x: 10; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 120; spacing: 1; Txt { text: hd.modelData.name; size: 12; weight: Font.Medium; width: parent.width; elide: Text.ElideRight } Txt { text: hd.modelData.ok ? hd.modelData.where : App.t.gunNoShop; size: 11; color: hd.modelData.ok ? Theme.secondary : Theme.orange } }
                    Txt { anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } text: hd.modelData.price; weight: Font.DemiBold; size: 12 }
                }
                footer: Txt { text: App.t.gunSelect; size: 11; color: Theme.tertiary; topPadding: 10; leftPadding: 10 }
            }
        }
    }

    // ---------- Gespeichert / Gunsmith ----------
    ListView {
        id: list
        visible: Guns.ready && (p.tab === "saved" || p.tab === "smith")
        anchors { top: head.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: parent.bottom; rightMargin: -12 }
        clip: true; spacing: 8; model: p.tab === "smith" ? Guns.smith : p.tab === "saved" ? Guns.saved : []; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        delegate: Rectangle {
            id: ld
            required property var modelData
            readonly property bool smith: modelData.want !== undefined
            width: list.width - 12; height: 66; radius: 18; color: lh.hovered ? (Theme.dark ? "#333338" : "#f7f7fa") : p.card; border.width: 1; border.color: smith && modelData.open ? Theme.green : Theme.separator
            Pic { visible: !ld.smith; x: 12; anchors.verticalCenter: parent.verticalCenter; width: 70; height: 46; src: ld.modelData.icon || "" }
            Rectangle { visible: ld.smith; x: 14; width: 38; height: 38; radius: 12; color: ld.modelData.open ? Theme.green : Theme.fillHover; anchors.verticalCenter: parent.verticalCenter; Icon { anchors.centerIn: parent; name: "wrench"; color: "#ffffff"; size: 18 } }
            Column { anchors { left: parent.left; leftMargin: ld.smith ? 68 : 98; right: lb.left; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 3
                Txt { text: ld.modelData.name; size: 14; weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight }
                Txt { text: ld.modelData.gun + " · " + (ld.smith ? ld.modelData.want : App.t.gErgo + " " + ld.modelData.ergo + " · " + App.t.gRecoil + " " + ld.modelData.rv); size: 11; color: Theme.secondary; width: parent.width; elide: Text.ElideRight } }
            HoverHandler { id: lh; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: { if (ld.smith) Guns.solveSmith(ld.modelData.n); else Guns.openSaved(ld.modelData.id); p.tab = "build" } }
            Btn { id: lb; anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } icon: ld.smith ? "sparkles" : "trash-2"; tint: ld.smith ? Theme.accent : Theme.red; onClicked: { if (ld.smith) { Guns.solveSmith(ld.modelData.n); p.tab = "build" } else Guns.removeSaved(ld.modelData.id) } }
        }
        Empty { visible: list.count === 0; anchors.centerIn: parent; width: 300; icon: p.tab === "smith" ? "wrench" : "save"; title: p.tab === "smith" ? App.t.smithNone : App.t.gunSavedTab }
    }

    // ---------- Munition ----------
    Item {
        visible: Guns.ready && p.tab === "ammo"
        anchors { top: head.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: parent.bottom }
        Flow { id: cf; width: parent.width; spacing: 6; Repeater { model: Guns.calibers; Btn { required property var modelData; text: modelData.text; size: 12; implicitHeight: 28; active: Guns.caliber === modelData.key; onClicked: Guns.setCaliber(modelData.key) } } }
        readonly property real cw: 46
        Item {
            id: ah
            y: cf.height + 14; width: parent.width; height: 34
            component H: Txt { size: 11; weight: Font.DemiBold; color: Theme.secondary; horizontalAlignment: Text.AlignHCenter; anchors.bottom: parent.bottom }
            H { x: 210; width: 90; text: App.t.aDmg } H { x: 300; width: 90; text: App.t.aPen } H { x: 390; width: 60; text: App.t.aFrag } H { x: 450; width: 70; text: App.t.gRecoil }
            Txt { x: 530; text: App.t.aClass; size: 11; weight: Font.DemiBold; color: Theme.secondary }
            Repeater { model: 6; H { required property int index; x: 530 + index * 48; width: 46; text: index + 1 } }
            H { anchors.right: parent.right; anchors.rightMargin: 16; text: App.t.gunPrice }
        }
        ListView {
            id: al
            anchors { top: ah.bottom; topMargin: 6; left: parent.left; right: parent.right; bottom: parent.bottom } clip: true; spacing: 6; model: Guns.ammo; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
            delegate: Rectangle {
                id: ad
                required property var modelData
                required property int index
                width: al.width; height: 46; radius: 14; color: p.card; border.width: 1; border.color: Theme.separator
                component V: Txt { size: 14; weight: Font.DemiBold; horizontalAlignment: Text.AlignHCenter; anchors.verticalCenter: parent.verticalCenter }
                Txt { x: 16; anchors.verticalCenter: parent.verticalCenter; text: ad.modelData.name; size: 14; weight: Font.Bold; width: 190; elide: Text.ElideRight }
                V { x: 210; width: 90; text: (ad.modelData.num > 1 ? ad.modelData.num + "×" : "") + ad.modelData.dmg } V { x: 300; width: 90; text: ad.modelData.pen; color: Theme.accent } V { x: 390; width: 60; text: ad.modelData.frag + " %"; size: 12 }
                V { x: 450; width: 70; text: (ad.modelData.rec > 0 ? "+" : "") + ad.modelData.rec; size: 12; color: ad.modelData.rec > 0 ? Theme.red : ad.modelData.rec < 0 ? Theme.green : Theme.secondary }
                Repeater { model: ad.modelData.chance; Rectangle { required property int modelData; required property int index; x: 530 + index * 48; width: 44; height: 28; radius: 8; anchors.verticalCenter: parent.verticalCenter
                    color: modelData >= 80 ? "#2f9e4f" : modelData >= 50 ? "#7fa63a" : modelData >= 20 ? "#c98a1b" : modelData > 0 ? "#b5532f" : Theme.fill; Txt { anchors.centerIn: parent; text: parent.modelData; size: 12; weight: Font.Bold; color: parent.modelData > 0 ? "#ffffff" : Theme.tertiary } } }
                Column { anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter } Txt { anchors.right: parent.right; text: ad.modelData.price; weight: Font.DemiBold; size: 12 } Txt { anchors.right: parent.right; text: ad.modelData.where; size: 10; color: Theme.secondary } }
            }
            footer: Txt { text: App.t.aNote; size: 11; color: Theme.tertiary; topPadding: 10 }
        }
    }
}
