import QtQuick
import "."

Image {
    property string name
    property color color: Theme.label
    property int size: 16
    width: size; height: size
    sourceSize: Qt.size(size * 2, size * 2)
    source: name ? "image://icon/" + name + "/" + String(color).slice(-6) : ""
    smooth: true; mipmap: true
}
