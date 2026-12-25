import QtQuick
import "."

Text {
    property int size: 13
    property int weight: Font.Normal
    color: Theme.label
    font.family: Theme.font
    font.pixelSize: size
    font.weight: weight
    font.letterSpacing: size >= 20 ? -0.5 : size >= 15 ? -0.2 : 0
    textFormat: Text.PlainText
    renderType: Text.QtRendering
}
