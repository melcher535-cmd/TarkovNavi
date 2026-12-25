import QtQuick
import QtQuick.Shapes
import "Contours.js" as Contours
import "."

// Startbildschirm: Höhenlinien, Route läuft auf das Icon zu, Kompass rastet ein, Icon wandert an seinen Platz.
Item {
    id: s
    property real t: 0            // Ablauf 0..1
    property real leave: 0        // Übergang zur Startseite 0..1
    property point target: Qt.point(0, 0)   // Mitte des Logos auf der Startseite
    property real targetSize: 68
    property bool done: false
    readonly property real cx: width / 2
    readonly property real cy: height / 2 - 30
    readonly property bool loading: !App.ready
    readonly property color glow: "#ff8a1e"
    signal finished()
    function part(a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function ease(x) { return 1 - Math.pow(1 - x, 3) }
    function skip() { if (!done && !out.running) { intro.stop(); t = 1; go() } }
    function go() { if (s.loading) wait.start(); else if (!out.running && !done) out.start() }
    visible: !done
    Accessible.name: "Tarkov Navi"
    Component.onCompleted: if (App.splash && App.motion !== "off") intro.start(); else { done = true; finished() }

    NumberAnimation { id: intro; target: s; property: "t"; from: 0; to: 1; duration: App.motion === "full" ? 2300 : 900; onFinished: s.go() }
    Timer { id: wait; interval: 150; repeat: true; onTriggered: if (!s.loading || App.error) { stop(); s.go2() } }
    function go2() { out.start() }
    SequentialAnimation { id: out; NumberAnimation { target: s; property: "leave"; to: 1; duration: 720; easing.type: Easing.InOutCubic } ScriptAction { script: { s.done = true; s.finished() } } }

    Rectangle { anchors.fill: parent; color: "#101211"; opacity: 1 - Math.max(0, s.leave * 1.6 - 0.6) }
    Shape {   // Lichtschein hinter dem Icon
        x: s.cx; y: s.cy; opacity: s.ease(s.part(0.05, 0.6)) * (1 - s.leave); preferredRendererType: Shape.CurveRenderer
        ShapePath { strokeWidth: -1; fillGradient: RadialGradient { centerRadius: 620; focalRadius: 0; GradientStop { position: 0; color: "#66ff8a1e" } GradientStop { position: 0.35; color: "#22ff8a1e" } GradientStop { position: 1; color: "#00ff8a1e" } }
            PathAngleArc { radiusX: 620; radiusY: 620; startAngle: 0; sweepAngle: 360 } }
    }
    // Höhenlinien zeichnen sich von innen nach außen
    Repeater {
        model: Contours.rings
        Shape {
            id: ring
            required property string modelData
            required property int index
            readonly property real p: s.ease(s.part(index * 0.035, 0.35 + index * 0.045))
            x: s.cx; y: s.cy; opacity: p * (0.75 - index * 0.045) * (1 - s.leave); scale: 0.86 + 0.14 * p + s.leave * 0.25; rotation: (1 - p) * -14 + s.t * 3
            preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: "#5c6a5c"; strokeWidth: 1.4; fillColor: "transparent"; PathSvg { path: ring.modelData } }
        }
    }
    // Route
    Item {
        id: route
        // Stützpunkte einer Straße, dazwischen weich verbunden
        readonly property var stops: [[-0.56, 0.40], [-0.43, 0.20], [-0.33, 0.27], [-0.235, 0.10], [-0.13, 0.17], [0, 0]].map(p => Qt.point(s.cx + p[0] * Math.min(s.width, 1500), s.cy + p[1] * s.height))
        readonly property var pts: {
            const o = [], q = stops, at = i => q[Math.max(0, Math.min(q.length - 1, i))]
            for (let i = 0; i < q.length - 1; i++) for (let k = 0; k < 14; k++) {
                const t = k / 14, a = at(i - 1), b = at(i), c = at(i + 1), d = at(i + 2), h = (w, x, y, z) => 0.5 * (2 * x + (y - w) * t + (2 * w - 5 * x + 4 * y - z) * t * t + (3 * x - w - 3 * y + z) * t * t * t)
                o.push(Qt.point(h(a.x, b.x, c.x, d.x), h(a.y, b.y, c.y, d.y)))
            }
            o.push(q[q.length - 1]); return o
        }
        readonly property real f: s.loading && s.t >= 1 ? 0.25 + 0.75 * App.progress : s.ease(s.part(0.12, 0.7))
        function upTo(k) {
            let total = 0; const seg = []
            for (let i = 1; i < pts.length; i++) { const d = Math.hypot(pts[i].x - pts[i-1].x, pts[i].y - pts[i-1].y); seg.push(d); total += d }
            let left = total * k; const o = [pts[0]]
            for (let i = 0; i < seg.length; i++) { const q = Math.min(1, left / seg[i]); o.push(Qt.point(pts[i].x + (pts[i+1].x - pts[i].x) * q, pts[i].y + (pts[i+1].y - pts[i].y) * q)); left -= seg[i]; if (left <= 0) break }
            return o
        }
        readonly property var line: upTo(f)
        readonly property var tip: line[line.length - 1]
        anchors.fill: parent; opacity: 1 - Math.min(1, s.leave * 2)
        Shape {
            preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: "#40ff8a1e"; strokeWidth: 14; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; capStyle: ShapePath.RoundCap; PathPolyline { path: route.line } }
            ShapePath { strokeColor: s.glow; strokeWidth: 4; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; capStyle: ShapePath.RoundCap; PathPolyline { path: route.line } }
        }
        Repeater {
            model: 5
            Rectangle {
                required property int index
                readonly property real at: 0.12 + 0.58 * [0, 0.1, 0.18, 0.3, 0.46][index]
                readonly property real p: s.part(at, at + 0.08)
                x: route.stops[index].x - 8; y: route.stops[index].y - 8; width: 16; height: 16; radius: 8; color: "#101211"; border.width: 4; border.color: s.glow
                scale: p < 1 ? p * (1 + 0.6 * Math.sin(p * Math.PI)) : 1
            }
        }
        Rectangle { visible: route.f < 1; x: route.tip.x - 7; y: route.tip.y - 7; width: 14; height: 14; radius: 7; color: "#ffd9b0" }
    }
    // Kompassring
    Item {
        x: s.cx; y: s.cy; opacity: s.ease(s.part(0.2, 0.45)) * (1 - Math.min(1, s.leave * 2.2))
        rotation: (1 - s.ease(s.part(0.2, 0.85))) * -200
        Repeater {
            model: 72
            Rectangle { required property int index; readonly property bool big: index % 6 === 0; width: big ? 2.5 : 1.5; height: big ? 15 : 8; radius: 1; color: big ? s.glow : "#7a8478"; x: -width / 2; y: -134
                transform: Rotation { origin.x: width / 2; origin.y: 134; angle: index * 5 } }
        }
    }
    Shape {   // Nadel pendelt sich ein
        x: s.cx; y: s.cy; opacity: s.ease(s.part(0.25, 0.4)) * (1 - s.ease(s.part(0.66, 0.8))) 
        readonly property real p: s.part(0.25, 0.8)
        rotation: 260 * Math.exp(-4.2 * p) * Math.cos(p * 13)
        preferredRendererType: Shape.CurveRenderer
        ShapePath { strokeWidth: -1; fillColor: s.glow; startX: 0; startY: -104; PathLine { x: 13; y: 0 } PathLine { x: -13; y: 0 } }
        ShapePath { strokeWidth: -1; fillColor: "#8b938a"; startX: 0; startY: 104; PathLine { x: 13; y: 0 } PathLine { x: -13; y: 0 } }
    }
    Rectangle {   // Stoß beim Einrasten
        readonly property real p: s.part(0.72, 1)
        x: s.cx - width / 2; y: s.cy - height / 2; width: 150 + 420 * s.ease(p); height: width; radius: width / 2; color: "transparent"; border.width: 3; border.color: s.glow; opacity: p > 0 && p < 1 ? 0.7 * (1 - p) : 0
    }
    Image {
        readonly property real p: s.part(0.6, 0.84)
        readonly property real pop: p < 1 ? s.ease(p) * (1 + 0.14 * Math.sin(p * Math.PI)) : 1
        readonly property real size: 168 + (s.targetSize - 168) * s.leave
        source: assets + "icon_256.png"; mipmap: true; width: size; height: size; opacity: Math.min(1, p * 3); scale: 0.4 + 0.6 * pop
        x: s.cx + (s.target.x - s.cx) * s.leave - size / 2; y: s.cy + (s.target.y - s.cy) * s.leave - size / 2 - 50 * Math.sin(s.leave * Math.PI)
    }
    Column {
        anchors.horizontalCenter: parent.horizontalCenter; y: s.cy + 158; spacing: 8; opacity: s.ease(s.part(0.74, 0.95)) * (1 - Math.min(1, s.leave * 2.5))
        transform: Translate { y: (1 - s.ease(s.part(0.74, 0.95))) * 18 }
        Txt { text: "Tarkov Navi"; size: 38; weight: Font.Bold; color: "#ffffff"; anchors.horizontalCenter: parent.horizontalCenter }
        Txt { text: s.loading && s.t >= 1 ? App.t.loading : "by Deadcliff"; size: 14; color: "#a9b0a8"; anchors.horizontalCenter: parent.horizontalCenter }
    }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: s.skip() }
}
