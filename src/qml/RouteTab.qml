import QtQuick
import QtQuick.Controls.Basic
import "."

Item {
    id: r
    readonly property var steps: App.route.steps || []
    readonly property var end: App.route.end || ({})
    readonly property var missing: App.route.missing || []
    function metres(m) { return m >= 1000 ? (m / 1000).toLocaleString(Qt.locale(App.lang), "f", 1) + " km" : m + " m" }

    component Group: Column {
        property string title
        property var rows: []
        property string icon
        property color tint: Theme.accent
        property bool pack: false
        width: parent.width; visible: rows.length > 0; spacing: 6
        Txt { text: parent.title; size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 6; topPadding: 12 }
        Rectangle {
            width: parent.width; height: gcol.height + 8; radius: 16; color: Theme.card
            Column {
                id: gcol
                y: 4; width: parent.width
                Repeater {
                    model: parent.parent.parent.rows
                    Item {
                        id: gi
                        required property var modelData
                        width: gcol.width; height: gt.height + 14
                        readonly property bool pack: parent.parent.parent.pack
                        opacity: pack && modelData.packed ? 0.5 : 1
                        Behavior on opacity { NumberAnimation { duration: 200 } }
                        TapHandler { enabled: gi.pack; onTapped: App.togglePacked(gi.modelData.name) }
                        Check { visible: gi.pack; checked: gi.modelData.packed === true; tint: Theme.green; anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } onToggled: App.togglePacked(gi.modelData.name) }
                        Icon { id: gic; x: 13; y: 9; name: gi.parent.parent.parent.icon; color: gi.parent.parent.parent.tint; size: 15 }
                        Column {
                            id: gt
                            y: 7; anchors { left: parent.left; leftMargin: 38; right: parent.right; rightMargin: gi.pack ? 42 : 12 } spacing: 2
                            Txt { width: parent.width; wrapMode: Text.WordWrap; weight: Font.Medium; text: (gi.modelData.count > 1 ? gi.modelData.count + "× " : "") + gi.modelData.name }
                            Txt { width: parent.width; elide: Text.ElideRight; size: 11; color: Theme.secondary; text: (gi.modelData.fir ? App.t.fir + " · " : "") + gi.modelData.for }
                        }
                    }
                }
            }
        }
    }

    Flickable {
        anchors.fill: parent; anchors.rightMargin: -10; anchors.bottomMargin: 50; clip: true
        contentHeight: col.height + 12; boundsBehavior: Flickable.StopAtBounds; ScrollBar.vertical: Bar {}
        Column {
            id: col
            width: parent.width - 10; spacing: 4
            Item {
                visible: r.steps.length > 0; width: parent.width; height: 44
                Btn { visible: App.live.x !== undefined; text: App.t.fromHere; icon: "navigation-2"; size: 12; implicitHeight: 34; anchors { right: parent.right; rightMargin: 42; top: parent.top } onClicked: App.replanFromHere() }
                Btn { icon: "copy"; anchors { right: parent.right; top: parent.top } implicitHeight: 34; Accessible.name: App.t.copyRoute; onClicked: App.copyRoute() }
            Row {
                spacing: 10; leftPadding: 6
                Txt { id: tot; property real shown: App.route.total || 0; Behavior on shown { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } } text: r.metres(Math.round(shown)); size: 28; weight: Font.Bold }
                Txt { text: r.steps.length + " " + (r.steps.length === 1 ? App.t.stop : App.t.stops); size: 14; color: Theme.secondary; anchors.baseline: tot.baseline }
            }
            }
            Rectangle {
                visible: r.steps.length > 0; width: parent.width; height: 40; radius: 14; color: App.timeCheck.tight ? Qt.rgba(Theme.red.r, Theme.red.g, Theme.red.b, 0.15) : Theme.card
                Icon { x: 13; anchors.verticalCenter: parent.verticalCenter; name: "timer"; size: 15; color: App.timeCheck.tight ? Theme.red : Theme.green }
                Txt { x: 38; anchors.verticalCenter: parent.verticalCenter; text: (App.timeCheck.tight ? App.t.tight + ": " : "") + "~" + App.timeCheck.need + " " + App.t.of + " " + App.timeCheck.left + " " + App.t.minutes; weight: Font.DemiBold; size: 12; color: App.timeCheck.tight ? Theme.red : Theme.label }
                Btn { visible: App.timeCheck.tight && App.timeCheck.drop > 0; anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } text: App.t.shorten; icon: "scissors"; size: 11; implicitHeight: 28; onClicked: App.shorten() }
                Btn { visible: App.skipped > 0 && !App.timeCheck.tight; anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } text: "+" + App.skipped; icon: "refresh-cw"; size: 11; implicitHeight: 28; Accessible.name: App.t.restore; onClicked: App.unskip() }
            }
            Item { visible: r.steps.length === 0 && r.missing.length === 0; width: parent.width; height: 220; Empty { anchors.centerIn: parent; width: parent.width - 50; icon: "route"; title: App.t.noRoute; sub: App.t.noRouteSub } }
            Rectangle {
                visible: r.steps.length > 0; width: parent.width; height: sc.height; radius: 16; color: Theme.card
                Column {
                    id: sc
                    width: parent.width
                    component Stop: Item {
                        id: sp
                        property string badge
                        property string icon
                        property color tint: Theme.accent
                        property string title
                        property string sub
                        property string dist
                        property string hint
                        property bool first: false
                        property bool last: false
                        property bool on: false
                        signal tapped()
                        width: parent.width; height: Math.max(50, tc.height + 20)
                        Rectangle { anchors.fill: parent; anchors.margins: 3; radius: 13; color: sp.on ? Theme.fillHover : ph.hovered ? Theme.fill : "transparent" }
                        Rectangle { visible: !sp.first; x: 24; width: 2; height: 12; color: Theme.fillHover }
                        Rectangle { visible: !sp.last; x: 24; y: 34; width: 2; height: parent.height - 34; color: Theme.fillHover }
                        Rectangle { x: 13; y: 11; width: 24; height: 24; radius: 12; color: sp.tint
                            Txt { visible: sp.badge; anchors.centerIn: parent; text: sp.badge; color: "#ffffff"; size: 11; weight: Font.Bold }
                            Icon { visible: sp.icon; anchors.centerIn: parent; name: sp.icon; color: "#ffffff"; size: 13 } }
                        Column {
                            id: tc
                            y: 10; anchors { left: parent.left; leftMargin: 48; right: ds.left; rightMargin: 8 } spacing: 2
                            Txt { text: sp.title; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight; weight: Font.Medium }
                            Txt { visible: sp.sub; text: sp.sub; width: parent.width; elide: Text.ElideRight; size: 11; color: Theme.secondary }
                            Txt { visible: sp.hint; text: sp.hint; width: parent.width; wrapMode: Text.WordWrap; size: 11; weight: Font.DemiBold; color: Theme.orange }
                        }
                        Txt { id: ds; text: sp.dist; size: 11; color: Theme.secondary; y: 13; anchors { right: parent.right; rightMargin: 13 } }
                        HoverHandler { id: ph; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: sp.tapped() }
                    }
                    Stop { first: true; icon: "footprints"; tint: Theme.tertiary; title: App.spawn.name || ""; sub: App.t.start; onTapped: App.focusOn(App.spawn.x, App.spawn.y) }
                    Repeater {
                        model: r.steps
                        Stop {
                            required property var modelData
                            badge: modelData.nr; tint: modelData.kind === "story" ? Theme.purple : modelData.kind === "loot" ? Theme.orange : Theme.accent
                            title: modelData.text; sub: (modelData.who ? modelData.who + " · " : "") + modelData.title + (modelData.floorName ? " · " + modelData.floorName : "") + (modelData.optional ? " · " + App.t.optional : "")
                            hint: [modelData.time.length ? App.windowText(modelData.time, App.clock.a) : "", modelData.doneBy ? modelData.doneBy + " " + App.t.hasDone : ""].filter(x => x).join(" · ")
                            dist: r.metres(modelData.dist); on: App.detail.id === modelData.id || App.detail.id === modelData.ref
                            last: modelData.nr === r.steps.length && r.end.name === undefined
                            onTapped: App.openStep(modelData.id)
                        }
                    }
                    Stop { visible: r.end.name !== undefined; height: visible ? Math.max(50, implicitHeight, 64) : 0; last: true; icon: "log-out"; tint: Theme.green; title: r.end.name || ""; sub: r.end.note || App.t.extract; dist: r.end.dist !== undefined ? r.metres(r.end.dist) : ""; onTapped: App.focusOn(r.end.x, r.end.y) }
                }
            }
            Column {
                visible: r.missing.length > 0; width: parent.width; spacing: 6
                Txt { text: App.t.noPlace; size: 12; weight: Font.DemiBold; color: Theme.secondary; leftPadding: 6; topPadding: 14 }
                Txt { text: App.t.noPlaceSub; size: 11; color: Theme.tertiary; width: parent.width; wrapMode: Text.WordWrap; leftPadding: 6; rightPadding: 6 }
                Rectangle {
                    width: parent.width; height: mc.height + 8; radius: 16; color: Theme.card
                    Column {
                        id: mc
                        y: 4; width: parent.width
                        Repeater {
                            model: r.missing
                            Item {
                                id: mi
                                required property var modelData
                                width: mc.width; height: Math.max(44, mt.height + 16)
                                HoverHandler { cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: App.open(mi.modelData.kind, mi.modelData.kind === "story" ? mi.modelData.id : mi.modelData.ref) }
                                Column {
                                    id: mt
                                    y: 8; anchors { left: parent.left; leftMargin: 13; right: pb.left; rightMargin: 8 } spacing: 2
                                    Txt { text: mi.modelData.text; width: parent.width; wrapMode: Text.WordWrap; weight: Font.Medium; size: 12 }
                                    Txt { text: mi.modelData.title; width: parent.width; elide: Text.ElideRight; size: 11; color: Theme.secondary }
                                    Txt { visible: text; text: mi.modelData.time.length ? App.windowText(mi.modelData.time, App.clock.a) : ""; width: parent.width; wrapMode: Text.WordWrap; size: 11; weight: Font.DemiBold; color: Theme.orange }
                                }
                                Btn { id: pb; y: 8; anchors { right: parent.right; rightMargin: 10 } icon: "map-pin"; implicitHeight: 28; size: 12; Accessible.name: App.t.setPlace; onClicked: App.startPin(mi.modelData.id) }
                            }
                        }
                    }
                }
            }
            Group { title: App.t.unreachable; icon: "info"; tint: Theme.orange; rows: (App.route.unreachable || []).map(u => ({ name: u.text, count: 1, fir: false, for: u.title })) }
            Item {
                visible: App.pack.total > 0; width: parent.width; height: 46
                Txt { text: App.pack.done === App.pack.total ? App.t.packDone : App.t.packList; size: 15; weight: Font.DemiBold; color: App.pack.done === App.pack.total ? Theme.green : Theme.label; x: 6; anchors.bottom: parent.bottom }
                Txt { text: App.pack.done + "/" + App.pack.total; weight: Font.DemiBold; color: Theme.secondary; anchors { right: parent.right; rightMargin: 6; bottom: parent.bottom } }
            }
            Group { pack: true; title: App.t.keys; icon: "key-round"; tint: Theme.orange; rows: App.loadout.keys || [] }
            Group { pack: true; title: App.t.bring; icon: "backpack"; rows: App.loadout.bring || [] }
            Group { title: App.t.handIn; icon: "package"; tint: Theme.green; rows: App.loadout.hand || [] }
        }
    }
    Item {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 40
        Btn { visible: App.route.steps !== undefined; text: App.t.endRoute; style: "plain"; tint: Theme.red; anchors.verticalCenter: parent.verticalCenter; onClicked: App.endRoute() }
        Btn { visible: r.steps.length > 0 && App.raid.index === undefined; text: App.t.startRaid; icon: "navigation"; style: "filled"; tint: Theme.green; implicitHeight: 38; anchors { right: parent.right; verticalCenter: parent.verticalCenter } onClicked: preview.open() }
        RaidPreview { id: preview; objectName: "preview" }
        Btn { visible: r.steps.length === 0; text: App.t.plan; icon: "route"; style: "filled"; implicitHeight: 38; enabled: App.canPlan; anchors { right: parent.right; verticalCenter: parent.verticalCenter } onClicked: App.planRoute() }
    }
}
