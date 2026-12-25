import QtQuick
import "."

Column {
    property string icon
    property string title
    property string sub
    spacing: 8
    Icon { name: parent.icon; size: 34; color: Theme.tertiary; anchors.horizontalCenter: parent.horizontalCenter }
    Txt { text: parent.title; size: 15; weight: Font.DemiBold; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap }
    Txt { text: parent.sub; color: Theme.secondary; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; lineHeight: 1.2 }
}
