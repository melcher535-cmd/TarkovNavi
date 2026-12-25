pragma Singleton
import QtQuick

// Farben und Maße nach den Apple-Systemfarben (hell/dunkel).
QtObject {
    readonly property bool dark: App.dark
    readonly property color label: dark ? "#ffffff" : "#1d1d1f"
    readonly property color secondary: dark ? "#a1a1a8" : "#6b6b70"
    readonly property color tertiary: dark ? "#6f6f76" : "#9a9aa0"
    readonly property var accents: ({ blue: ["#0a84ff", "#007aff"], orange: ["#ff9f0a", "#f08a00"], green: ["#30d158", "#28a745"], purple: ["#bf5af2", "#af52de"], red: ["#ff453a", "#ff3b30"], teal: ["#40c8e0", "#1a9fb8"], pink: ["#ff375f", "#ff2d55"] })
    readonly property color accent: (accents[App.accent] || accents.blue)[dark ? 0 : 1]
    readonly property bool lively: App.motion === "full"     // große Effekte
    readonly property bool moving: App.motion !== "off"      // kleine Übergänge und Dauerschleifen
    readonly property color green: dark ? "#30d158" : "#28a745"
    readonly property color red: dark ? "#ff453a" : "#ff3b30"
    readonly property color orange: dark ? "#ff9f0a" : "#f08a00"
    readonly property color purple: dark ? "#bf5af2" : "#af52de"
    readonly property color teal: dark ? "#40c8e0" : "#1a9fb8"
    property color base: dark ? "#1c1c1e" : "#f2f2f7"
    Behavior on base { ColorAnimation { duration: 320 } }
    property color glass: dark ? "#c71e1e21" : "#d6f7f7fa"
    Behavior on glass { ColorAnimation { duration: 320 } }
    property color glassEdge: dark ? "#26ffffff" : "#a0ffffff"
    Behavior on glassEdge { ColorAnimation { duration: 320 } }
    property color glassLine: dark ? "#50000000" : "#1c000000"
    Behavior on glassLine { ColorAnimation { duration: 320 } }
    property color popover: dark ? "#fa2a2a2e" : "#fdffffff"
    Behavior on popover { ColorAnimation { duration: 320 } }
    property color fill: dark ? "#1fffffff" : "#12000000"
    Behavior on fill { ColorAnimation { duration: 320 } }
    property color fillHover: dark ? "#2effffff" : "#1e000000"
    Behavior on fillHover { ColorAnimation { duration: 320 } }
    property color card: dark ? "#12ffffff" : "#b8ffffff"
    Behavior on card { ColorAnimation { duration: 320 } }
    property color separator: dark ? "#1cffffff" : "#16000000"
    Behavior on separator { ColorAnimation { duration: 320 } }
    property color thumb: dark ? "#6a6a72" : "#ffffff"
    Behavior on thumb { ColorAnimation { duration: 320 } }
    property color shadow: dark ? "#90000000" : "#38000000"
    Behavior on shadow { ColorAnimation { duration: 320 } }
    readonly property string font: "Inter"
    readonly property int radius: 20
    readonly property int quick: 140
    readonly property int smooth: 240
}
