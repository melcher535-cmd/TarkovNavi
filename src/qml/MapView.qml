import QtQuick
import QtQuick.Window
import QtQuick.Shapes
import "."

Item {
    id: v
    property real insetLeft: 0
    property real insetRight: 0
    property real fitZoom: 1
    property real zoom: 1
    property string hovered: ""
    readonly property real rel: zoom / fitZoom
    readonly property bool picking: App.mode === "spawn"
    clip: true

    function clampPan() {
        const w = App.mapW * zoom, h = App.mapH * zoom, m = 120
        world.x = Math.min(width - insetRight - m, Math.max(insetLeft + m - w, world.x))
        world.y = Math.min(height - m, Math.max(m - h, world.y))
    }
    // Anfangsstück (0..1) der Route in Bildschirmgröße
    function partial(raw, f) {
        if (raw.length < 2) return []
        let total = 0; const seg = []
        for (let i = 1; i < raw.length; i++) { const d = Math.hypot(raw[i].x - raw[i-1].x, raw[i].y - raw[i-1].y); seg.push(d); total += d }
        let left = total * f; const out = [Qt.point(raw[0].x * zoom, raw[0].y * zoom)]
        for (let i = 0; i < seg.length; i++) {
            const a = raw[i], b = raw[i + 1], k = seg[i] > 0 ? Math.min(1, left / seg[i]) : 1
            out.push(Qt.point((a.x + (b.x - a.x) * k) * zoom, (a.y + (b.y - a.y) * k) * zoom))
            left -= seg[i]; if (left <= 0 && f < 1) break
        }
        return out
    }
    function fit(animated) {
        if (!App.mapW || width < 50) return
        const aw = width - insetLeft - insetRight - 40, ah = height - 130
        fitZoom = Math.min(aw / App.mapW, ah / App.mapH)
        go(fitZoom, insetLeft + 20 + (aw - App.mapW * fitZoom) / 2, 80 + (ah - App.mapH * fitZoom) / 2, animated)
    }
    function go(z, x, y, animated) {
        anim.stop()
        if (!animated) { zoom = z; world.x = x; world.y = y; return }
        az.to = z; ax.to = x; ay.to = y; anim.start()
    }
    function zoomAt(px, py, f, animated) {
        const z = Math.max(fitZoom * 0.7, Math.min(fitZoom * 22, zoom * f)), k = z / zoom
        go(z, px - (px - world.x) * k, py - (py - world.y) * k, animated)
        if (!animated) clampPan()
    }
    function center(x, y) {
        const z = Math.max(zoom, fitZoom * 2.6)
        go(z, insetLeft + (width - insetLeft - insetRight) / 2 - x * z, height / 2 - y * z, true)
    }
    // Kameraflug entlang der Route beim Raidstart
    property real flight: 0
    property var course: []
    function along(k) { const q = partial(course.map(p => p), k); const l = q[q.length - 1]; return Qt.point(l.x / zoom, l.y / zoom) }
    onFlightChanged: if (cam.running) {
        const z = fitZoom * (1.5 + 1.1 * Math.sin(Math.PI * Math.min(1, flight * 1.02))), q = along(1 - flight)
        zoom = z; world.x = insetLeft + (width - insetLeft - insetRight) / 2 - q.x * z; world.y = height / 2 - 40 - q.y * z
    }
    SequentialAnimation { id: cam; NumberAnimation { target: v; property: "flight"; from: 0; to: 1; duration: Math.min(4200, 1600 + v.course.length * 160); easing.type: Easing.InOutSine } ScriptAction { script: if (App.raid.x !== undefined) v.center(App.raid.x, App.raid.y) } }
    Connections { target: App; function onFly(line) { if (Theme.lively && line.length > 1) { anim.stop(); v.course = line; cam.restart() } } }
    onWidthChanged: if (rel < 1.05) fit(false)
    onHeightChanged: if (rel < 1.05) fit(false)
    Connections { target: App; function onMapChanged() { if (v.lastMap !== App.mapId) { v.lastMap = App.mapId; v.fit(false) } } function onFocusOn(x, y) { if (!cam.running) v.center(x, y) } }
    property string lastMap: ""

    ParallelAnimation {
        id: anim
        NumberAnimation { id: az; target: v; property: "zoom"; duration: 380; easing.type: Easing.InOutCubic }
        NumberAnimation { id: ax; target: world; property: "x"; duration: 380; easing.type: Easing.InOutCubic }
        NumberAnimation { id: ay; target: world; property: "y"; duration: 380; easing.type: Easing.InOutCubic }
    }

    Rectangle { anchors.fill: parent; color: Theme.base }

    WheelHandler {
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: e => { cam.stop(); if (App.mapId) v.zoomAt(point.position.x, point.position.y, Math.pow(1.0016, e.angleDelta.y), false) }
    }
    PinchHandler { target: null; onActiveScaleChanged: d => v.zoomAt(centroid.position.x, centroid.position.y, d, false) }
    DragHandler {
        id: drag
        target: null; cursorShape: Qt.ClosedHandCursor
        property real sx; property real sy
        onActiveChanged: if (active) { anim.stop(); cam.stop(); sx = world.x; sy = world.y }
        onActiveTranslationChanged: if (active) { world.x = sx + activeTranslation.x; world.y = sy + activeTranslation.y; v.clampPan() }
    }
    TapHandler {
        onTapped: p => { if (App.mode === "pin") App.mapClicked((p.position.x - world.x) / v.zoom, (p.position.y - world.y) / v.zoom) }
        onDoubleTapped: p => { if (App.mapId && !App.mode) v.zoomAt(p.position.x, p.position.y, 2, true) }
    }
    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: p => { if (App.mapId && !App.mode) { ping.px = (p.position.x - world.x) / v.zoom; ping.py = (p.position.y - world.y) / v.zoom; ping.x = Math.min(p.position.x, v.width - 280); ping.y = Math.min(p.position.y, v.height - 130); ping.open() } }
    }
    PingMenu { id: ping; objectName: "ping" }
    HoverHandler { cursorShape: App.mode === "pin" ? Qt.CrossCursor : Qt.OpenHandCursor }

    Item {
        id: world
        width: App.mapW * v.zoom; height: App.mapH * v.zoom
        Image {   // Vorige Etage gleitet wie im Aufzug hinaus
            id: ghost
            property real k: 1
            width: parent.width; height: parent.height; asynchronous: false; cache: false; mipmap: true; visible: k < 1; opacity: 1 - k; y: -base.dir * k * v.height * 0.35; scale: 1 + base.dir * 0.06 * k
        }
        Image {
            id: base
            property int dir: 0
            property string lastUrl: ""
            property int lastFloor: 0
            y: ghost.k < 1 ? dir * (1 - ghost.k) * v.height * 0.35 : 0
            onSourceChanged: {
                const f = App.floors, a = f.findIndex(q => q.index === lastFloor), b = f.findIndex(q => q.index === App.floor)
                if (Theme.lively && lastUrl && App.floor !== lastFloor && a >= 0 && b >= 0) { dir = b < a ? -1 : 1; ghost.source = lastUrl; lift.restart() }
                lastUrl = App.image; lastFloor = App.floor
            }
            NumberAnimation { id: lift; target: ghost; property: "k"; from: 0; to: 1; duration: 520; easing.type: Easing.OutCubic; onFinished: ghost.source = "" }
            width: parent.width; height: parent.height; source: App.image; asynchronous: true; retainWhileLoading: true
            smooth: true; mipmap: true; cache: false
            opacity: App.image && status !== Image.Error ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 260 } }
        }
        // Beim Hineinzoomen: schärfere Kacheln nur für den sichtbaren Ausschnitt
        Item {
            id: sharp
            property string place: App.mapId + "/" + App.floor + "/" + App.image
            onPlaceChanged: { tiles.clear(); look.restart() }
            opacity: base.opacity; visible: ghost.k >= 1
            function refresh() {
                if (!App.mapW || !v.visible) return
                const z = v.zoom, rows = App.tiles(-world.x / z, -world.y / z, (v.width - world.x) / z, (v.height - world.y) / z, z * Screen.devicePixelRatio), have = {}
                for (let i = 0; i < tiles.count; i++) have[tiles.get(i).url] = true
                for (const t of rows) if (!have[t.url]) tiles.append({ url: t.url, src: t.src, level: t.level, px: t.x, py: t.y, size: t.size })
                if (tiles.count > 220) { const want = {}; for (const t of rows) want[t.url] = true; for (let i = 0; i < tiles.count && tiles.count > 140;) if (!want[tiles.get(i).url]) tiles.remove(i); else i++ }
            }
            ListModel { id: tiles }
            Timer { id: look; interval: 160; onTriggered: sharp.refresh() }
            Connections { target: v; function onZoomChanged() { look.start() } function onWidthChanged() { look.start() } function onHeightChanged() { look.start() } }
            Connections { target: world; function onXChanged() { look.start() } function onYChanged() { look.start() } }
            Connections { target: App; function onTileReady(u, s) { for (let i = 0; i < tiles.count; i++) if (tiles.get(i).url === u) { tiles.setProperty(i, "src", s); break } } function onImageChanged() { look.restart() } }
            Repeater {
                model: tiles
                Image {
                    required property string src
                    required property int level
                    required property real px
                    required property real py
                    required property real size
                    z: level; x: px * v.zoom; y: py * v.zoom; width: size * v.zoom + 0.5; height: width; source: src; asynchronous: true; smooth: true; mipmap: true
                    opacity: status === Image.Ready ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 220 } }
                }
            }
        }
        Shape {
            id: line
            property real grow: 1
            readonly property var raw: App.route.line || []
            readonly property string sig: raw.map(p => Math.round(p.x) + "," + Math.round(p.y)).join(";")
            onSigChanged: if (raw.length > 1) draw.restart()
            NumberAnimation { id: draw; target: line; property: "grow"; from: 0; to: 1; duration: Math.min(2200, 500 + line.raw.length * 130); easing.type: Easing.InOutCubic }
            property var pts: v.partial(raw, grow)
            readonly property int passed: App.raid.index === undefined || App.panic ? 0 : Math.min(App.raid.index, raw.length - 1)
            property real doneF: { let t = 0, d = 0; for (let i = 1; i < raw.length; i++) { const q = Math.hypot(raw[i].x - raw[i-1].x, raw[i].y - raw[i-1].y); t += q; if (i <= passed) d += q } return t ? d / t : 0 }
            Behavior on doneF { enabled: Theme.moving; NumberAnimation { duration: 900; easing.type: Easing.InOutCubic } }
            readonly property var donePts: doneF > 0 ? v.partial(raw, doneF) : []
            opacity: App.panic ? 0.35 : 1
            visible: pts.length > 1
            preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: Theme.dark ? "#ffffff" : "#ffffff"; strokeWidth: 8; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; capStyle: ShapePath.RoundCap; PathPolyline { path: line.pts } }
            ShapePath { strokeColor: Theme.accent; strokeWidth: 5; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; capStyle: ShapePath.RoundCap; PathPolyline { path: line.pts } }
            ShapePath { strokeColor: line.donePts.length > 1 ? Theme.green : "transparent"; strokeWidth: 5; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; capStyle: ShapePath.RoundCap; PathPolyline { path: line.donePts } }
            ShapePath {
                strokeColor: "#b0ffffff"; strokeWidth: 2.2; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                strokeStyle: ShapePath.DashLine; dashPattern: [0.1, 8]; PathPolyline { path: line.pts }
                NumberAnimation on dashOffset { from: 0; to: -8.1; duration: 900; loops: Animation.Infinite; running: line.visible && Theme.moving }
            }
        }
    }

    // Laufspur und Notausgang
    Item {
        x: world.x; y: world.y
        Shape {
            visible: App.trail.length > 1; preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: Theme.orange; strokeWidth: 3; fillColor: "transparent"; strokeStyle: ShapePath.DashLine; dashPattern: [1.5, 2]; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin; PathPolyline { path: App.trail.length > 1 ? App.trail.map(p => Qt.point(p.x * v.zoom, p.y * v.zoom)) : [] } }
        }
        Shape {
            visible: App.panicLine.length > 1; preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: "#ffffff"; strokeWidth: 9; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathPolyline { path: App.panicLine.map(p => Qt.point(p.x * v.zoom, p.y * v.zoom)) } }
            ShapePath { strokeColor: Theme.red; strokeWidth: 6; fillColor: "transparent"; capStyle: ShapePath.RoundCap; strokeStyle: ShapePath.DashLine; dashPattern: [2, 1.6]; PathPolyline { path: App.panicLine.map(p => Qt.point(p.x * v.zoom, p.y * v.zoom)) }
                NumberAnimation on dashOffset { from: 0; to: -3.6; duration: 500; loops: Animation.Infinite; running: App.panicLine.length > 1 && Theme.moving } }
        }
    }

    // Marker behalten ihre Größe unabhängig vom Zoom.
    Item {
        anchors.fill: parent
        opacity: v.picking ? 0.35 : 1
        Behavior on opacity { NumberAnimation { duration: Theme.smooth } }
        Repeater {
            model: App.markers
            Item {
                id: mk
                required property var modelData
                required property int index
                readonly property bool isLabel: modelData.kind === "label"
                readonly property bool big: modelData.kind === "extract" || modelData.kind === "transit"
                readonly property bool showName: hh.hovered || (big && v.rel > 1.7) || (modelData.kind === "boss" && v.rel > 2.2)
                readonly property color tint: ({ extract: Theme.green, transit: Theme.teal, boss: Theme.red, lock: Theme.orange })[modelData.kind] || Theme.label
                x: world.x + modelData.x * v.zoom; y: world.y + modelData.y * v.zoom
                z: hh.hovered ? 50 : isLabel ? 0 : big ? 3 : 2
                visible: x > -80 && y > -40 && x < v.width + 80 && y < v.height + 40 && (isLabel ? v.rel > 1.25 : modelData.kind !== "lock" || v.rel > 1.5 || hh.hovered)
                Txt {
                    visible: mk.isLabel; anchors.centerIn: parent; text: mk.modelData.title; size: 11; weight: Font.DemiBold
                    color: Theme.dark ? "#d8d8de" : "#4a4a50"; style: Text.Outline; styleColor: Theme.dark ? "#a0000000" : "#d0ffffff"
                }
                Rectangle {
                    id: dot
                    visible: !mk.isLabel; anchors.centerIn: parent
                    width: mk.big ? 24 : 20; height: width; radius: mk.big ? 8 : width / 2
                    color: mk.tint; border.width: 1.5; border.color: "#ffffff"; opacity: mk.modelData.dim ? 0.4 : 1
                    scale: hh.hovered ? 1.2 : 1
                    Behavior on scale { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutCubic } }
                    Icon { anchors.centerIn: parent; size: mk.big ? 14 : 11; color: "#ffffff"; name: ({ extract: "log-out", transit: "arrow-right-left", boss: "skull", lock: "key-round" })[mk.modelData.kind] || "" }
                    HoverHandler { id: hh; cursorShape: Qt.PointingHandCursor }
                    TapHandler { enabled: mk.modelData.kind === "extract" && !App.mode; onTapped: App.setExtract(mk.modelData.key) }
                }
                Rectangle {
                    visible: !mk.isLabel && mk.showName
                    anchors { top: dot.bottom; topMargin: 4; horizontalCenter: dot.horizontalCenter }
                    width: nm.width + 16; height: nm.height + 8; radius: 9; color: Theme.popover
                    Column {
                        id: nm
                        anchors.centerIn: parent
                        Txt { text: mk.modelData.title + (mk.modelData.kind === "boss" ? "  " + mk.modelData.sub : ""); size: 11; weight: Font.DemiBold; anchors.horizontalCenter: parent.horizontalCenter }
                        Txt { visible: hh.hovered && mk.modelData.sub && mk.modelData.kind !== "boss"; text: mk.modelData.sub; size: 11; color: Theme.secondary; width: Math.min(230, implicitWidth); wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter; anchors.horizontalCenter: parent.horizontalCenter }
                    }
                }
            }
        }
    }

    // Quest-Ziele: blau, gewählt größer, aktiv orange; Klick öffnet die Quest
    Repeater {
        model: App.questDots
        Item {
            id: qd
            required property var modelData
            readonly property bool open: App.detail.id === modelData.id
            x: world.x + modelData.x * v.zoom; y: world.y + modelData.y * v.zoom; z: qh.hovered ? 53 : open ? 39 : modelData.on ? 35 : 34
            visible: x > -30 && y > -30 && x < v.width + 30 && y < v.height + 30; opacity: v.picking ? 0.25 : 1
            Rectangle { anchors.centerIn: parent; width: qd.modelData.on || qd.open ? 20 : 15; height: width; radius: width / 2; color: qd.modelData.active ? Theme.orange : Theme.accent; border.width: 2; border.color: "#ffffff"; scale: qh.hovered ? 1.35 : 1
                Behavior on scale { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutBack } }
                Icon { visible: qd.modelData.on; anchors.centerIn: parent; name: "check"; size: 11; color: "#ffffff" } }
            MouseArea { id: qh; readonly property bool hovered: containsMouse; anchors.centerIn: parent; width: 24; height: 24; enabled: !App.mode; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: App.open("quest", qd.modelData.id) }
            Rectangle { visible: qh.hovered; y: 16; x: -width / 2; width: qt.width + 18; height: qt.height + 10; radius: 10; color: Theme.popover
                Column { id: qt; x: 9; y: 5; Txt { text: qd.modelData.title; size: 12; weight: Font.DemiBold } Txt { text: qd.modelData.sub; size: 11; color: Theme.secondary; width: Math.min(250, implicitWidth); wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight } } }
        }
    }

    Repeater {
        model: v.picking ? App.spawns : []
        Item {
            id: sp
            required property var modelData
            required property int index
            x: world.x + modelData.x * v.zoom; y: world.y + modelData.y * v.zoom; z: 60
            Rectangle {
                anchors.centerIn: parent; width: 40; height: 40; radius: 20; color: Theme.green; opacity: 0.25
                SequentialAnimation on scale { loops: Animation.Infinite; NumberAnimation { from: 0.7; to: 1.15; duration: 1100; easing.type: Easing.InOutSine } NumberAnimation { to: 0.7; duration: 1100; easing.type: Easing.InOutSine } }
            }
            Rectangle {
                anchors.centerIn: parent; width: 26; height: 26; radius: 9; color: Theme.green; border.width: 2; border.color: "#ffffff"
                Icon { anchors.centerIn: parent; name: "footprints"; color: "#ffffff"; size: 14 }
                scale: sh.hovered ? 1.35 : 1
                Behavior on scale { NumberAnimation { duration: Theme.quick } }
            }
            Item { anchors.centerIn: parent; width: 30; height: 30; HoverHandler { id: sh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: App.pickSpawn(sp.index) } }
        }
    }

    // Route
    Repeater {
        model: App.route.steps || []
        Rectangle {
            id: st
            required property var modelData
            readonly property bool sel: App.detail.id === modelData.id || App.detail.id === modelData.ref || (App.raid.nr === modelData.nr)
            readonly property bool passed: App.raid.index !== undefined && modelData.nr <= App.raid.index
            property real pop: 0
            opacity: passed ? 0.45 : 1
            Behavior on opacity { NumberAnimation { duration: Theme.smooth } }
            SequentialAnimation on pop { PauseAnimation { duration: 250 + 120 * st.modelData.nr } NumberAnimation { to: 1; duration: 340; easing.type: Easing.OutBack; easing.overshoot: 2.4 } }
            x: world.x + modelData.x * v.zoom - width / 2; y: world.y + modelData.y * v.zoom - height / 2; z: sel ? 45 : 40
            width: 28; height: 28; radius: 14
            color: passed ? Theme.green : modelData.kind === "story" ? Theme.purple : modelData.kind === "loot" ? Theme.orange : Theme.accent
            Behavior on color { ColorAnimation { duration: Theme.smooth } }
            property real grow: sth.hovered || sel ? 1.2 : 1
            Behavior on grow { NumberAnimation { duration: Theme.quick; easing.type: Easing.OutBack } }
            border.width: 2.5; border.color: "#ffffff"; scale: pop * grow
            Icon { visible: st.passed; anchors.centerIn: parent; name: "check"; color: "#ffffff"; size: 14 }
            Txt { visible: !st.passed; anchors.centerIn: parent; text: st.modelData.nr; color: "#ffffff"; weight: Font.Bold; size: 12 }
            HoverHandler { id: sth; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: App.openStep(st.modelData.id) }
        }
    }
    Rectangle {
        visible: App.route.end !== undefined && App.route.end.name !== undefined
        readonly property var e: App.route.end || ({})
        x: world.x + (e.x || 0) * v.zoom - 15; y: world.y + (e.y || 0) * v.zoom - 15; z: 41
        width: 30; height: 30; radius: 10; color: Theme.green; border.width: 2.5; border.color: "#ffffff"
        Icon { anchors.centerIn: parent; name: "log-out"; color: "#ffffff"; size: 15 }
    }
    Rectangle {
        visible: App.spawn.x !== undefined
        x: world.x + (App.spawn.x || 0) * v.zoom - 11; y: world.y + (App.spawn.y || 0) * v.zoom - 11; z: 42
        width: 22; height: 22; radius: 11; color: Theme.accent; border.width: 4; border.color: "#ffffff"
    }
    Item {
        visible: App.raid.x !== undefined; z: 38
        x: world.x + (App.raid.x || 0) * v.zoom; y: world.y + (App.raid.y || 0) * v.zoom
        Repeater {
            model: 2
            Rectangle {
                id: pulse
                required property int index
                property real t: 0
                anchors.centerIn: parent; width: 30 + 90 * t; height: width; radius: width / 2; color: "transparent"
                border.width: 3; border.color: App.raid.kind === "extract" ? Theme.green : Theme.accent; opacity: 0.8 * (1 - t)
                SequentialAnimation on t { loops: Animation.Infinite; running: App.raid.x !== undefined
                    PauseAnimation { duration: pulse.index * 900 } NumberAnimation { from: 0; to: 1; duration: 1800; easing.type: Easing.OutCubic } PauseAnimation { duration: (1 - pulse.index) * 900 } }
            }
        }
    }
    component Person: Item {
        id: pr
        property color tint: Theme.accent
        property real angle: 0
        property string label
        property real px
        property real py
        x: world.x + px * v.zoom; y: world.y + py * v.zoom
        Behavior on px { NumberAnimation { duration: 600; easing.type: Easing.InOutCubic } }
        Behavior on py { NumberAnimation { duration: 600; easing.type: Easing.InOutCubic } }
        Item {
            rotation: pr.angle
            Behavior on rotation { RotationAnimation { duration: 500; direction: RotationAnimation.Shortest; easing.type: Easing.OutCubic } }
            Shape {   // Sichtkegel
                x: -46; y: -78; width: 92; height: 78; preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    strokeWidth: -1
                    fillGradient: RadialGradient { centerX: 46; centerY: 78; centerRadius: 76; focalX: 46; focalY: 78; GradientStop { position: 0; color: Qt.rgba(pr.tint.r, pr.tint.g, pr.tint.b, 0.55) } GradientStop { position: 1; color: Qt.rgba(pr.tint.r, pr.tint.g, pr.tint.b, 0) } }
                    startX: 46; startY: 78; PathLine { x: 8; y: 12 } PathArc { x: 84; y: 12; radiusX: 76; radiusY: 76 } PathLine { x: 46; y: 78 }
                }
            }
        }
        Rectangle { x: -13; y: -13; width: 26; height: 26; radius: 13; color: pr.tint; border.width: 3.5; border.color: "#ffffff"
            Icon { anchors.centerIn: parent; name: "navigation-2"; color: "#ffffff"; size: 13; rotation: pr.angle } }
        Rectangle { visible: !!pr.label; y: 18; x: -width / 2; width: nl.width + 14; height: 20; radius: 10; color: pr.tint; Txt { id: nl; anchors.centerIn: parent; text: pr.label; color: "#ffffff"; size: 11; weight: Font.DemiBold } }
    }
    Repeater {
        model: App.squadInfo.members.filter(m => m.x !== undefined && m.x !== null)
        Person { required property var modelData; z: 46; px: modelData.x; py: modelData.y; angle: modelData.angle; tint: modelData.color; label: modelData.name }
    }
    Person { visible: App.live.x !== undefined; z: 47; px: App.live.x || 0; py: App.live.y || 0; angle: App.live.angle || 0; tint: Theme.accent }
    // Todesorte: je öfter an einer Ecke, desto kräftiger
    Repeater {
        model: App.deaths
        Item {
            id: dt
            required property var modelData
            x: world.x + modelData.x * v.zoom; y: world.y + modelData.y * v.zoom; z: dh.hovered ? 51 : 36
            Rectangle { anchors.centerIn: parent; width: Math.min(150, 34 + 16 * dt.modelData.n) * Math.max(1, Math.min(2, v.rel * 0.6)); height: width; radius: width / 2; color: Theme.red; opacity: Math.min(0.3, 0.1 + 0.04 * dt.modelData.n) }
            Rectangle { anchors.centerIn: parent; width: 20; height: 20; radius: 10; color: Theme.dark ? "#3a1a1a" : "#ffffff"; border.width: 1.5; border.color: Theme.red; Icon { anchors.centerIn: parent; name: "skull"; size: 11; color: Theme.red } HoverHandler { id: dh } TapHandler { acceptedButtons: Qt.LeftButton; onDoubleTapped: App.removeDeath(dt.modelData.id) } }
            Rectangle { visible: dh.hovered; y: 16; x: -width / 2; width: dl.width + 16; height: dl.height + 8; radius: 9; color: Theme.popover; Txt { id: dl; x: 8; y: 4; text: dt.modelData.when + " · " + dt.modelData.mode + (dt.modelData.n > 1 ? " · " + App.t.deathMany.replace("{}", dt.modelData.n) : ""); size: 11; weight: Font.DemiBold } }
        }
    }
    // Eigene Notizen
    Repeater {
        model: App.notes
        Item {
            id: nt
            required property var modelData
            x: world.x + modelData.x * v.zoom; y: world.y + modelData.y * v.zoom; z: nh.hovered || nt.open ? 52 : 37
            property bool open: false
            Rectangle { id: nb; x: -14; y: -14; width: 28; height: 28; radius: 9; color: nt.modelData.color; border.width: 2; border.color: "#ffffff"; scale: nh.hovered ? 1.15 : 1; Behavior on scale { NumberAnimation { duration: 140 } } Icon { anchors.centerIn: parent; name: nt.modelData.icon; color: "#ffffff"; size: 15 }
                HoverHandler { id: nh; cursorShape: Qt.PointingHandCursor } TapHandler { onTapped: nt.open = !nt.open } }
            Rectangle {
                visible: nh.hovered || nt.open || v.rel > 3; y: 18; x: -width / 2; width: Math.max(nx.width, na.visible ? na.width : 0) + 20; height: nx.height + (na.visible ? 40 : 10); radius: 12; color: Theme.popover
                Txt { id: nx; x: 10; y: 5; text: (nt.modelData.owner ? nt.modelData.owner + ": " : "") + (nt.modelData.text || App.t.note); size: 12; weight: Font.DemiBold }
                Row { id: na; visible: nt.open && nt.modelData.mine; x: 6; y: nx.height + 8; spacing: 6; Btn { icon: "users"; implicitHeight: 26; size: 11; active: nt.modelData.share; Accessible.name: App.t.noteShare; onClicked: App.shareNote(nt.modelData.id) } Btn { icon: "trash-2"; implicitHeight: 26; size: 11; tint: Theme.red; Accessible.name: App.t.delete; onClicked: App.removeNote(nt.modelData.id) } }
            }
        }
    }
    // Ring beim Abhaken
    Item {
        id: burst
        property real px; property real py; property real t: 1
        x: world.x + px * v.zoom; y: world.y + py * v.zoom; z: 44; visible: t < 1
        Connections { target: App; function onMoment(k, d) { if (k === "stop" && Theme.moving) { burst.px = d.x; burst.py = d.y; ba.restart(); if (d.last) party.fire() } } }
        NumberAnimation { id: ba; target: burst; property: "t"; from: 0; to: 1; duration: 850; easing.type: Easing.OutCubic }
        Repeater { model: 2; Rectangle { required property int index; anchors.centerIn: parent; width: 28 + (120 + 60 * index) * burst.t; height: width; radius: width / 2; color: "transparent"; border.width: 5 * (1 - burst.t) + 0.5; border.color: Theme.green; opacity: 1 - burst.t } }
        Repeater { model: 10; Rectangle { required property int index; readonly property real a: index * Math.PI / 5; width: 6; height: 6; radius: 3; color: index % 2 ? Theme.green : "#ffffff"; x: Math.cos(a) * 62 * burst.t - 3; y: Math.sin(a) * 62 * burst.t - 3; opacity: 1 - burst.t } }
    }
    Confetti { id: party; anchors.centerIn: parent; width: 1; height: 1; z: 90 }
    // Aufgezeichneter Weg als Film
    Item {
        id: film
        property var pts: []
        property real t: 0
        readonly property int i: Math.max(0, Math.min(pts.length - 2, Math.floor(t)))
        readonly property real f: t - i
        readonly property var a: pts.length > 1 && pts[i] ? pts[i] : ({ x: 0, y: 0, angle: 0, t: 0 })
        readonly property var b: pts.length > 1 && pts[i + 1] ? pts[i + 1] : a
        visible: pts.length > 1; anchors.fill: parent; z: 48
        Connections { target: App; function onReplay(p) { film.pts = p; fa.to = p.length - 1; fa.duration = Math.min(20000, 1200 * (p.length - 1)); fs.restart() } function onMapChanged() { if (App.mapId !== v.lastMap) film.stop() } }
        function stop() { fs.stop(); pts = [] }
        SequentialAnimation { id: fs; PauseAnimation { duration: 900 } NumberAnimation { id: fa; target: film; property: "t"; from: 0 } PauseAnimation { duration: 1500 } }
        Shape { x: world.x; y: world.y; preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: "#60ff9f0a"; strokeWidth: 4; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; PathPolyline { path: film.pts.length > 1 ? film.pts.map(p => Qt.point(p.x * v.zoom, p.y * v.zoom)) : [] } }
            ShapePath { strokeColor: Theme.orange; strokeWidth: 5; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; capStyle: ShapePath.RoundCap; PathPolyline { path: film.pts.length > 1 ? film.pts.slice(0, film.i + 1).map(p => Qt.point(p.x * v.zoom, p.y * v.zoom)).concat([Qt.point((film.a.x + (film.b.x - film.a.x) * film.f) * v.zoom, (film.a.y + (film.b.y - film.a.y) * film.f) * v.zoom)]) : [] } } }
        Person { px: film.a.x + (film.b.x - film.a.x) * film.f; py: film.a.y + (film.b.y - film.a.y) * film.f; angle: film.a.angle || 0; tint: Theme.orange; label: Math.floor((film.a.t + (film.b.t - film.a.t) * film.f) / 60) + ":" + String(Math.floor((film.a.t + (film.b.t - film.a.t) * film.f) % 60)).padStart(2, "0") }
        Btn { anchors { bottom: parent.bottom; bottomMargin: 24 } x: v.insetLeft + (v.width - v.insetLeft - width) / 2; icon: "x"; text: App.t.close; onClicked: film.stop() }
    }
    // Squad-Pings
    Repeater {
        model: App.pings
        Item {
            id: pg
            required property var modelData
            x: world.x + modelData.x * v.zoom; y: world.y + modelData.y * v.zoom; z: 48
            Repeater {
                model: 2
                Rectangle {
                    id: ring
                    required property int index
                    property real t: 0
                    anchors.centerIn: parent; width: 34 + 80 * t; height: width; radius: width / 2; color: "transparent"; border.width: 4 * (1 - t) + 1; border.color: pg.modelData.color; opacity: 1 - t
                    SequentialAnimation on t { loops: Animation.Infinite; PauseAnimation { duration: ring.index * 700 } NumberAnimation { from: 0; to: 1; duration: 1400; easing.type: Easing.OutCubic } PauseAnimation { duration: (1 - ring.index) * 700 } }
                }
            }
            Rectangle { anchors.centerIn: parent; width: 34; height: 34; radius: 17; color: pg.modelData.color; border.width: 2.5; border.color: "#ffffff"
                scale: 0; NumberAnimation on scale { from: 0; to: 1; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 2.6 }
                Icon { anchors.centerIn: parent; name: pg.modelData.icon; color: "#ffffff"; size: 17 } }
            Rectangle { y: 24; x: -width / 2; width: pl.width + 16; height: 22; radius: 11; color: pg.modelData.color; Txt { id: pl; anchors.centerIn: parent; text: pg.modelData.label; color: "#ffffff"; size: 11; weight: Font.DemiBold } }
        }
    }
    // Ausgewählte Ziele der Detailansicht, wenn keine Route sie zeigt
    Repeater {
        model: (App.detail.objectives || []).filter(o => o.placed && !(App.route.steps || []).some(s => s.id === o.id))
        Item {
            required property var modelData
            x: world.x + modelData.x * v.zoom; y: world.y + modelData.y * v.zoom; z: 39
            Icon { name: "map-pin"; size: 34; color: Theme.dark ? "#ffd60a" : "#e08a00"; x: -17; y: -32 }
        }
    }
}
