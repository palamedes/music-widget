import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    readonly property alias backend: backendItem
    readonly property var cfg: Plasmoid.configuration

    // Accent colour per network, used for the tab underline and "now playing" marks.
    readonly property var accents: ({
        di: "#1e88e5", radiotunes: "#e53950", rockradio: "#f4511e",
        jazzradio: "#a1887f", classicalradio: "#8e6cc9", zenradio: "#26a69a",
    })
    function accentFor(network) {
        return accents[network] || Kirigami.Theme.highlightColor
    }

    Backend {
        id: backendItem
        onAvailableChanged: if (available) root.pushOptions()
    }

    function pushOptions() {
        backend.setOptions({
            quality: cfg.quality,
            notifications: cfg.trackNotifications,
        })
    }

    Connections {
        target: Plasmoid.configuration
        function onQualityChanged() { root.pushOptions() }
        function onTrackNotificationsChanged() { root.pushOptions() }
    }

    Plasmoid.icon: "radio"
    Plasmoid.status: backend.active ? PlasmaCore.Types.ActiveStatus : PlasmaCore.Types.PassiveStatus

    toolTipMainText: backend.channel ? backend.channel.name : Plasmoid.title
    toolTipSubText: {
        const t = backend.track
        if (backend.active && t) {
            return [t.artist, t.title].filter(x => x).join(" – ")
        }
        return backend.active ? i18n("Playing") : i18n("Stopped")
    }

    switchWidth: Kirigami.Units.gridUnit * 14
    switchHeight: Kirigami.Units.gridUnit * 16

    // On the desktop show the whole card; in a panel show an icon with a popup.
    preferredRepresentation: Plasmoid.formFactor === PlasmaCore.Types.Planar
                             ? fullRepresentation : compactRepresentation

    compactRepresentation: CompactView {}
    fullRepresentation: FullView {}

    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: backend.active ? i18n("Stop") : i18n("Play")
            icon.name: backend.active ? "media-playback-stop" : "media-playback-start"
            enabled: backend.loggedIn && backend.channel !== null
            onTriggered: backend.playPause()
        },
        PlasmaCore.Action {
            text: i18n("Sign Out")
            icon.name: "system-log-out"
            visible: backend.loggedIn
            onTriggered: backend.logout()
        }
    ]
}
