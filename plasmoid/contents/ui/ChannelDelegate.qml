/* One channel row: icon, name, description, a playing mark and a star. */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami

PlasmaComponents.ItemDelegate {
    id: row

    // Roles from FullView's ListModel.
    required property int cid
    required property string name
    required property string description
    required property string image
    required property bool favorite
    property string network

    readonly property var backend: root.backend
    readonly property bool current: backend.channel !== null
                                    && backend.channel.network === network
                                    && backend.channel.id === cid
    readonly property bool playingThis: current && backend.active
    readonly property color accent: root.accentFor(network)
    readonly property bool starBusy: backend.pendingFavorites[network + ":" + cid] === true

    onClicked: {
        if (!playingThis) {
            backend.play(network, cid)
        }
    }

    PlasmaComponents.ToolTip.text: description
    PlasmaComponents.ToolTip.visible: hovered && description.length > 0
    PlasmaComponents.ToolTip.delay: Kirigami.Units.toolTipDelay * 3

    contentItem: RowLayout {
        spacing: Kirigami.Units.largeSpacing

        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 3
            radius: 1
            color: row.accent
            opacity: row.current ? 1 : 0
        }

        Kirigami.ShadowedImage {
            Layout.preferredWidth: Kirigami.Units.iconSizes.medium
            Layout.preferredHeight: Kirigami.Units.iconSizes.medium
            radius: Kirigami.Units.cornerRadius
            color: Kirigami.Theme.alternateBackgroundColor
            source: row.image
            sourceSize.width: 128
            sourceSize.height: 128
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0

            PlasmaComponents.Label {
                Layout.fillWidth: true
                text: row.name
                font.weight: row.current ? Font.Bold : Font.Normal
                elide: Text.ElideRight
            }
            PlasmaComponents.Label {
                Layout.fillWidth: true
                visible: text.length > 0
                text: row.description
                font: Kirigami.Theme.smallFont
                opacity: 0.7
                elide: Text.ElideRight
                maximumLineCount: 1
            }
        }

        Kirigami.Icon {
            Layout.preferredWidth: Kirigami.Units.iconSizes.small
            Layout.preferredHeight: Kirigami.Units.iconSizes.small
            visible: row.playingThis
            source: "media-playback-playing"
            color: row.accent
        }

        PlasmaComponents.ToolButton {
            icon.name: row.favorite ? "starred-symbolic" : "non-starred-symbolic"
            icon.color: row.favorite ? row.accent : Kirigami.Theme.textColor
            enabled: !row.starBusy
            display: PlasmaComponents.AbstractButton.IconOnly
            text: row.favorite ? i18n("Remove from favorites") : i18n("Add to favorites")
            PlasmaComponents.ToolTip.text: text
            PlasmaComponents.ToolTip.visible: hovered
            PlasmaComponents.ToolTip.delay: Kirigami.Units.toolTipDelay
            onClicked: row.backend.setFavorite(row.network, row.cid, !row.favorite)
        }
    }
}
