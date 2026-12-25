import QtQuick
import QtQuick.Effects
import "."

// Milchglas-Panel. Muss direktes Kind der Ebene über der Karte sein (gleicher Ursprung).
Item {
    id: g
    property Item backdrop
    property int radius: Theme.radius
    property color tint: Theme.glass
    default property alias content: inner.data

    RectangularShadow {
        anchors.fill: parent; radius: g.radius; blur: 34; spread: 0
        offset: Qt.vector2d(0, 10); color: Theme.shadow
    }
    ShaderEffectSource {
        id: grab
        anchors.fill: parent; visible: false
        sourceItem: g.backdrop
        sourceRect: Qt.rect(g.x, g.y, g.width, g.height)
        textureSize: Qt.size(Math.max(1, g.width / 2), Math.max(1, g.height / 2))
    }
    Rectangle { id: shape; anchors.fill: parent; radius: g.radius; visible: false; layer.enabled: true; antialiasing: true }
    MultiEffect {
        anchors.fill: parent; source: grab; autoPaddingEnabled: false
        blurEnabled: true; blur: 1; blurMax: 40; saturation: 0.35
        maskEnabled: true; maskSource: shape; maskThresholdMin: 0.5; maskSpreadAtMin: 1
    }
    Rectangle { anchors.fill: parent; radius: g.radius; color: g.tint; border.width: 1; border.color: Theme.glassLine }
    Rectangle { anchors.fill: parent; anchors.margins: 1; radius: g.radius - 1; color: "transparent"; border.width: 1; border.color: Theme.glassEdge }
    // Klicks und Mausrad nicht an die Karte durchreichen
    MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons; onWheel: w => w.accepted = true }
    Item { id: inner; anchors.fill: parent }
}
