import QtQuick
import "."

Item {
    id: s
    property var options: []      // [{key, text, icon?}]
    property string value
    property color tint: Theme.thumb
    signal picked(string key)
    implicitHeight: 32
    implicitWidth: options.length * 72
    readonly property int current: options.findIndex(o => o.key === value)
    Rectangle { anchors.fill: parent; radius: height / 2; color: Theme.fill }
    Rectangle {
        visible: s.current >= 0
        x: 2 + s.current * (s.width - 4) / Math.max(1, s.options.length)
        y: 2; width: (s.width - 4) / Math.max(1, s.options.length); height: s.height - 4
        radius: height / 2; color: s.tint
        Behavior on x { NumberAnimation { duration: Theme.smooth; easing.type: Easing.OutCubic } }
    }
    Row {
        anchors.fill: parent; anchors.margins: 2
        Repeater {
            model: s.options
            Item {
                required property var modelData
                width: (s.width - 4) / s.options.length; height: s.height - 4
                Accessible.role: Accessible.RadioButton; Accessible.name: modelData.text
                Txt {
                    anchors.centerIn: parent; text: modelData.text; size: 13
                    weight: s.value === modelData.key ? Font.DemiBold : Font.Medium
                    color: s.value === modelData.key ? (s.tint === Theme.thumb ? Theme.label : "#ffffff") : Theme.secondary
                }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: s.picked(modelData.key) }
            }
        }
    }
}
