import QtQuick
import QtQuick.Shapes
import "."

Row {
    id: s
    spacing: 14
    readonly property var d: App.progressInfo
    component Meter: Rectangle {
        id: m
        property string label
        property var part: ({ done: 0, total: 0 })
        property color tint: Theme.accent
        property real f: part.total ? part.done / part.total : 0
        Behavior on f { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
        width: (s.width - 3 * 14) / 4; height: 78; radius: 20; color: Theme.dark ? "#29292d" : "#ffffff"; border.width: 1; border.color: Theme.separator
        Shape {
            x: 15; anchors.verticalCenter: parent.verticalCenter; width: 48; height: 48; preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeWidth: 6; strokeColor: Theme.fillHover; fillColor: "transparent"; PathAngleArc { centerX: 24; centerY: 24; radiusX: 21; radiusY: 21; startAngle: 0; sweepAngle: 360 } }
            ShapePath { strokeWidth: m.f > 0 ? 6 : -1; strokeColor: m.tint; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: 24; centerY: 24; radiusX: 21; radiusY: 21; startAngle: -90; sweepAngle: 360 * m.f } }
        }
        Txt { x: 15; width: 48; horizontalAlignment: Text.AlignHCenter; anchors.verticalCenter: parent.verticalCenter; text: Math.round(m.f * 100) + "%"; size: 11; weight: Font.Bold }
        Column { x: 76; anchors.verticalCenter: parent.verticalCenter; spacing: 2; Txt { text: m.label; weight: Font.DemiBold; size: 14 } Txt { text: m.part.done + " " + App.t.of + " " + m.part.total; size: 12; color: Theme.secondary } }
    }
    Meter { label: App.t.quests; part: s.d.quests }
    Meter { label: App.t.kappaOnly; part: s.d.kappa; tint: Theme.orange }
    Meter { label: App.t.story; part: s.d.story; tint: Theme.purple }
    Rectangle {
        width: (s.width - 3 * 14) / 4; height: 78; radius: 20; color: Theme.dark ? "#29292d" : "#ffffff"; border.width: 1; border.color: Theme.separator
        Column { x: 18; anchors.verticalCenter: parent.verticalCenter; spacing: 2; Txt { text: App.t.yourLevel; size: 12; color: Theme.secondary } Txt { text: s.d.available + " " + App.t.available.toLowerCase(); size: 11; color: Theme.tertiary } }
        Stepper { anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } value: App.level; from: 1; to: 79; onMoved: v => App.setLevel(v) }
    }
}
