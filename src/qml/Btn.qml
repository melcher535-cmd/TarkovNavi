import QtQuick
import "."

// style: "filled" | "gray" | "plain"
Item {
    id: b
    property string text
    property string icon
    property string style: "gray"
    property color tint: Theme.accent
    property int size: 13
    property bool active: false
    readonly property color fg: !enabled ? Theme.tertiary : style === "filled" || active ? "#ffffff" : style === "plain" ? tint : Theme.label
    signal clicked()
    implicitHeight: 32
    implicitWidth: text ? row.implicitWidth + (style === "plain" ? 8 : 26) : implicitHeight
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text || icon
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed: clicked()
    scale: ma.pressed ? 0.96 : 1
    Behavior on scale { NumberAnimation { duration: 110; easing.type: Easing.OutCubic } }

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: b.style === "filled" || b.active ? (b.enabled ? b.tint : Theme.fill)
             : b.style === "plain" ? (ma.containsMouse && !b.text ? Theme.fill : "transparent")
             : (ma.containsMouse ? Theme.fillHover : Theme.fill)
        border.width: b.activeFocus && b.focusReason !== Qt.MouseFocusReason ? 2 : 0
        border.color: Theme.accent
        Behavior on color { ColorAnimation { duration: Theme.quick } }
        Rectangle { anchors.fill: parent; radius: parent.radius; color: "#ffffff"; opacity: (b.style === "filled" && ma.containsMouse && b.enabled) ? 0.1 : 0 }
    }
    property int focusReason: Qt.MouseFocusReason
    onActiveFocusChanged: if (activeFocus) focusReason = Qt.TabFocusReason
    Row {
        id: row
        anchors.centerIn: parent; spacing: 6
        Icon { visible: b.icon; name: b.icon; color: b.fg; size: b.size + 3; anchors.verticalCenter: parent.verticalCenter }
        Txt { visible: b.text; text: b.text; color: b.fg; size: b.size; weight: b.style === "plain" ? Font.Medium : Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: b.clicked() }
}
