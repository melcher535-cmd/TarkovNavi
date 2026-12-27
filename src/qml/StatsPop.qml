import QtQuick
import QtQuick.Controls.Basic
import "."

// Zahlen der Statistikseite übernehmen: aus einem Screenshot oder von Hand.
Popover {
    id: p
    width: 400; padding: 18
    readonly property var keys: ["raids", "ok", "dead", "mia", "left", "run"]
    function fill(v) { for (let i = 0; i < keys.length; i++) rep.itemAt(i).set(v[keys[i]] || 0) }
    onAboutToShow: fill(App.gameStats)
    Connections { target: App; function onStatsRead(v) { p.fill(v) } }
    contentItem: Column {
        spacing: 12
        Txt { text: App.t.statTitle + " · " + App.modeName; size: 17; weight: Font.Bold }
        Txt { width: parent.width; wrapMode: Text.WordWrap; text: App.t.statSub; size: 12; color: Theme.secondary; lineHeight: 1.15 }
        Btn { width: parent.width; implicitHeight: 38; text: App.t.statRead; icon: "scan-text"; style: "filled"; onClicked: App.readGameStats() }
        Txt { width: parent.width; wrapMode: Text.WordWrap; text: App.t.statHow; size: 11; color: Theme.tertiary; lineHeight: 1.15 }
        Grid {
            columns: 3; spacing: 10
            Repeater {
                id: rep
                model: p.keys
                Column {
                    id: c
                    required property string modelData
                    function set(n) { ti.text = n }
                    readonly property int number: Number(ti.text || 0)
                    spacing: 4
                    Txt { text: App.t["st_" + c.modelData]; size: 11; color: Theme.secondary }
                    Rectangle { width: 114; height: 34; radius: 12; color: Theme.fill; border.width: ti.activeFocus ? 1.5 : 0; border.color: Theme.accent
                        TextInput { id: ti; anchors { fill: parent; leftMargin: 12; rightMargin: 12 } verticalAlignment: TextInput.AlignVCenter; color: Theme.label; font.family: Theme.font; font.pixelSize: 15; font.weight: Font.DemiBold; maximumLength: 5; selectByMouse: true; clip: true
                            validator: RegularExpressionValidator { regularExpression: /\d*/ } } }
                }
            }
        }
        Item {
            width: parent.width; height: 34
            Btn { text: App.t.statClear; style: "plain"; tint: Theme.red; onClicked: { App.setGameStats({}); p.close() } }
            Btn { anchors.right: parent.right; text: App.t.statSave; icon: "check"; onClicked: { const v = {}; for (let i = 0; i < p.keys.length; i++) v[p.keys[i]] = rep.itemAt(i).number; App.setGameStats(v); if (App.gameStats.raids === v.raids) p.close() } }
        }
    }
}
