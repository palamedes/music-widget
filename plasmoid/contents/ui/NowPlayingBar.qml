/* Bottom of the card: artwork, what's playing, play/stop, volume, quality. */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami

import "networks.js" as Networks

ColumnLayout {
    id: bar

    readonly property var backend: root.backend
    readonly property var ch: backend.channel
    readonly property var t: backend.track
    readonly property bool showTrack: root.cfg.showNowPlaying && t !== null && backend.status === "playing"
    property int volumeBeforeMute: 50

    spacing: Kirigami.Units.smallSpacing

    function statusText() {
        if (!ch) {
            return i18n("Pick a channel above")
        }
        const where = ch.name + " · " + ch.networkName
        switch (backend.status) {
        case "error":
            return backend.error || i18n("Something went wrong")
        case "connecting":
            return backend.error || i18n("Connecting…")
        case "playing":
            if (backend.buffering) {
                return i18n("Buffering…")
            }
            return showTrack ? [t.artist, where].filter(x => x).join(" · ") : where
        default:
            return i18n("%1 · Stopped", where)
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        Kirigami.ShadowedImage {
            Layout.preferredWidth: Kirigami.Units.iconSizes.large + Kirigami.Units.smallSpacing * 2
            Layout.preferredHeight: Layout.preferredWidth
            radius: Kirigami.Units.cornerRadius
            color: Kirigami.Theme.alternateBackgroundColor
            visible: bar.ch !== null
            source: bar.showTrack && bar.t.artFile ? bar.t.artFile
                  : bar.ch ? (bar.ch.imageFile || bar.ch.image) : ""
            sourceSize.width: 256
            sourceSize.height: 256
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0

            PlasmaComponents.Label {
                Layout.fillWidth: true
                text: bar.showTrack ? (bar.t.title || bar.t.raw)
                                    : bar.ch ? bar.ch.name : i18n("Nothing playing")
                font.weight: Font.Bold
                elide: Text.ElideRight
            }
            PlasmaComponents.Label {
                Layout.fillWidth: true
                text: bar.statusText()
                color: bar.backend.status === "error" ? Kirigami.Theme.negativeTextColor
                                                      : Kirigami.Theme.textColor
                opacity: bar.backend.status === "error" ? 1 : 0.75
                elide: Text.ElideRight
                maximumLineCount: 2
                wrapMode: Text.Wrap
            }
        }

        PlasmaComponents.ToolButton {
            Layout.alignment: Qt.AlignVCenter
            icon.name: bar.backend.active ? "media-playback-stop" : "media-playback-start"
            icon.width: Kirigami.Units.iconSizes.medium
            icon.height: Kirigami.Units.iconSizes.medium
            enabled: bar.ch !== null && bar.backend.loggedIn
            display: PlasmaComponents.AbstractButton.IconOnly
            text: bar.backend.active ? i18n("Stop") : i18n("Play")
            onClicked: bar.backend.playPause()
            PlasmaComponents.ToolTip.text: text
            PlasmaComponents.ToolTip.visible: hovered
            PlasmaComponents.ToolTip.delay: Kirigami.Units.toolTipDelay
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.smallSpacing

        PlasmaComponents.ToolButton {
            icon.name: slider.value <= 0 ? "audio-volume-muted"
                     : slider.value < 34 ? "audio-volume-low"
                     : slider.value < 67 ? "audio-volume-medium" : "audio-volume-high"
            display: PlasmaComponents.AbstractButton.IconOnly
            text: slider.value <= 0 ? i18n("Unmute") : i18n("Mute")
            onClicked: {
                if (bar.backend.volume > 0) {
                    bar.volumeBeforeMute = bar.backend.volume
                    bar.backend.setVolume(0)
                } else {
                    bar.backend.setVolume(bar.volumeBeforeMute || 50)
                }
            }
        }

        PlasmaComponents.Slider {
            id: slider
            Layout.fillWidth: true
            from: 0
            to: 100
            stepSize: 1
            value: bar.backend.volume
            onMoved: bar.backend.setVolume(value)

            Connections {
                target: bar.backend
                function onVolumeChanged() {
                    if (!slider.pressed) {
                        slider.value = bar.backend.volume
                    }
                }
            }
        }

        PlasmaComponents.ToolButton {
            visible: root.cfg.showQualityPicker
            text: (Networks.qualities.find(q => q.key === root.cfg.quality) || Networks.qualities[0]).label
            icon.name: "audio-x-generic-symbolic"
            onClicked: qualityMenu.popup()
            PlasmaComponents.ToolTip.text: i18n("Stream quality")
            PlasmaComponents.ToolTip.visible: hovered
            PlasmaComponents.ToolTip.delay: Kirigami.Units.toolTipDelay

            PlasmaComponents.Menu {
                id: qualityMenu

                Instantiator {
                    model: Networks.qualities
                    delegate: PlasmaComponents.MenuItem {
                        required property var modelData
                        text: modelData.label
                        checkable: true
                        checked: root.cfg.quality === modelData.key
                        onTriggered: Plasmoid.configuration.quality = modelData.key
                    }
                    onObjectAdded: (index, object) => qualityMenu.insertItem(index, object)
                    onObjectRemoved: (index, object) => qualityMenu.removeItem(object)
                }
            }
        }
    }
}
