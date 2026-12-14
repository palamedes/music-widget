/* Panel icon: click opens the card, middle-click plays/stops,
   scroll changes the volume. */
import QtQuick
import org.kde.plasma.plasmoid
import org.kde.kirigami as Kirigami

MouseArea {
    id: compact

    readonly property var backend: root.backend
    property int wheelDelta: 0

    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
    hoverEnabled: true

    onClicked: mouse => {
        if (mouse.button === Qt.MiddleButton) {
            backend.playPause()
        } else {
            root.expanded = !root.expanded
        }
    }

    onWheel: wheel => {
        wheelDelta += wheel.angleDelta.y
        while (Math.abs(wheelDelta) >= 120) {
            const step = wheelDelta > 0 ? 5 : -5
            backend.setVolume(backend.volume + step)
            wheelDelta -= wheelDelta > 0 ? 120 : -120
        }
    }

    Kirigami.Icon {
        anchors.fill: parent
        source: backend.active ? "media-playback-playing" : Plasmoid.icon
        active: compact.containsMouse
    }
}
