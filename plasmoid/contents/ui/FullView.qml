/* The desktop card: network tabs, the channel list and the now-playing bar. */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.extras as PlasmaExtras
import org.kde.kirigami as Kirigami

import "networks.js" as Networks

PlasmaExtras.Representation {
    id: full

    readonly property var backend: root.backend
    readonly property var cfg: root.cfg

    Layout.preferredWidth: Kirigami.Units.gridUnit * 22
    Layout.preferredHeight: Kirigami.Units.gridUnit * 30
    Layout.minimumWidth: Kirigami.Units.gridUnit * 16
    Layout.minimumHeight: Kirigami.Units.gridUnit * 18

    collapseMarginsHint: true

    // Networks switched on in the settings (DI.FM if none are).
    readonly property var networks: {
        const on = Networks.all.filter(n => cfg.networks.indexOf(n.key) >= 0)
        return on.length ? on : [Networks.all[0]]
    }
    readonly property string network: networks.some(n => n.key === cfg.currentNetwork)
                                      ? cfg.currentNetwork : networks[0].key
    readonly property bool allView: cfg.browseAll && cfg.view === "all"
    readonly property var netData: backend.channelData[network] || null
    readonly property bool loading: !!backend.loading[network]
    readonly property bool signedIn: backend.ready && backend.loggedIn && !backend.authError
    property string search: ""
    property string notice: ""

    readonly property var visibleChannels: {
        if (!netData) {
            return []
        }
        let list = netData.channels || []
        if (!allView) {
            const byId = {}
            list.forEach(c => byId[c.id] = c)
            list = (netData.favorites || []).map(id => byId[id]).filter(c => c)
        }
        const q = search.trim().toLowerCase()
        if (q) {
            list = list.filter(c => c.name.toLowerCase().includes(q)
                               || (c.description || "").toLowerCase().includes(q))
        }
        return list
    }

    function reload(refresh) {
        backend.loadChannels(network, refresh)
    }

    function flash(message) {
        notice = message
        noticeTimer.restart()
    }

    // Keep the ListModel in step with visibleChannels without resetting the
    // scroll position when only a star or an icon changed.
    onVisibleChannelsChanged: syncModel()

    function syncModel() {
        const target = visibleChannels
        const same = target.length === channelModel.count
                     && target.every((c, i) => channelModel.get(i).cid === c.id)
        if (same) {
            target.forEach((c, i) => {
                const m = channelModel.get(i)
                if (m.favorite !== c.favorite) channelModel.setProperty(i, "favorite", c.favorite)
                if (m.image !== c.image) channelModel.setProperty(i, "image", c.image || "")
            })
            return
        }
        if (target.length === channelModel.count - 1) {
            // One row gone (un-starred in the favorites view): remove just that row.
            let i = 0
            while (i < target.length && target[i].id === channelModel.get(i).cid) {
                i++
            }
            const rest = target.slice(i)
            let match = true
            for (let j = 0; j < rest.length; j++) {
                if (channelModel.get(i + 1 + j).cid !== rest[j].id) {
                    match = false
                    break
                }
            }
            if (match) {
                channelModel.remove(i)
                return
            }
        }
        channelModel.clear()
        target.forEach(c => channelModel.append({
            cid: c.id, name: c.name, description: c.description || "",
            image: c.image || "", favorite: !!c.favorite,
        }))
    }

    ListModel {
        id: channelModel
    }

    onNetworkChanged: reload(false)
    Component.onCompleted: reload(false)

    Connections {
        target: full.backend
        function onNotice(message) { full.flash(message) }
        function onSerialChanged() { full.reload(false) }
        function onLoggedInChanged() { full.reload(false) }
        function onAvailableChanged() { if (full.backend.available) full.reload(false) }
    }

    Timer {
        id: noticeTimer
        interval: 6000
        onTriggered: full.notice = ""
    }

    header: PlasmaExtras.PlasmoidHeading {
        contentItem: ColumnLayout {
            spacing: Kirigami.Units.smallSpacing

            PlasmaComponents.TabBar {
                id: tabs
                Layout.fillWidth: true
                visible: full.networks.length > 1
                currentIndex: full.networks.findIndex(n => n.key === full.network)

                Repeater {
                    model: full.networks
                    PlasmaComponents.TabButton {
                        required property var modelData
                        text: modelData.name
                        onClicked: Plasmoid.configuration.currentNetwork = modelData.key
                    }
                }
            }

            Kirigami.Heading {
                Layout.fillWidth: true
                visible: full.networks.length === 1
                level: 3
                text: full.networks[0].name
                elide: Text.ElideRight
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing
                visible: full.signedIn

                PlasmaComponents.ToolButton {
                    visible: full.cfg.browseAll
                    icon.name: "starred-symbolic"
                    text: i18n("Favorites")
                    checkable: true
                    checked: !full.allView
                    onClicked: Plasmoid.configuration.view = "favorites"
                }
                PlasmaComponents.ToolButton {
                    visible: full.cfg.browseAll
                    icon.name: "view-list-symbolic"
                    text: i18n("All")
                    checkable: true
                    checked: full.allView
                    onClicked: Plasmoid.configuration.view = "all"
                }
                PlasmaExtras.SearchField {
                    Layout.fillWidth: true
                    placeholderText: full.allView ? i18n("Search channels…") : i18n("Search favorites…")
                    onTextChanged: full.search = text
                }
                PlasmaComponents.ToolButton {
                    icon.name: "view-refresh"
                    enabled: !full.loading
                    onClicked: full.reload(true)
                    display: PlasmaComponents.AbstractButton.IconOnly
                    text: i18n("Refresh channels and favorites")
                    PlasmaComponents.ToolTip.text: text
                    PlasmaComponents.ToolTip.visible: hovered
                    PlasmaComponents.ToolTip.delay: Kirigami.Units.toolTipDelay
                }
            }
        }
    }

    contentItem: Item {
        // Helper not installed or not running.
        PlasmaExtras.PlaceholderMessage {
            anchors.centerIn: parent
            width: parent.width - Kirigami.Units.gridUnit * 2
            visible: full.backend.helperMissing && !full.backend.available
            iconName: "dialog-warning"
            text: i18n("The background player isn't running")
            explanation: i18n("Run install.sh from the music-widget folder, or start it with:\nsystemctl --user start music-widget")
        }

        PlasmaComponents.BusyIndicator {
            anchors.centerIn: parent
            visible: !full.backend.helperMissing && !full.backend.ready
            running: visible
        }

        LoginView {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing
            visible: full.backend.ready && !full.signedIn
        }

        ColumnLayout {
            anchors.fill: parent
            spacing: 0
            visible: full.signedIn

            Kirigami.InlineMessage {
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.smallSpacing
                type: Kirigami.MessageType.Warning
                text: full.notice || (full.netData ? full.netData.error : "") || ""
                visible: text.length > 0
            }

            PlasmaComponents.ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true

                ListView {
                    id: list
                    clip: true
                    model: channelModel
                    currentIndex: -1
                    boundsBehavior: Flickable.StopAtBounds
                    delegate: ChannelDelegate {
                        width: ListView.view.width
                        network: full.network
                    }

                    PlasmaExtras.PlaceholderMessage {
                        anchors.centerIn: parent
                        width: parent.width - Kirigami.Units.gridUnit * 2
                        visible: list.count === 0 && !full.loading && full.netData !== null
                        iconName: full.search ? "edit-find" : "starred-symbolic"
                        text: full.search
                              ? i18n("Nothing matches “%1”", full.search)
                              : full.allView ? i18n("No channels")
                                             : i18n("No %1 favorites yet", Networks.nameOf(full.network))
                        explanation: full.search || full.allView ? ""
                                   : full.cfg.browseAll ? i18n("Open “All” and tap a star to add some.")
                                                        : i18n("Add favorites on the website, then refresh.")
                    }

                    PlasmaComponents.BusyIndicator {
                        anchors.centerIn: parent
                        visible: full.loading && list.count === 0
                        running: visible
                    }
                }
            }
        }
    }

    footer: PlasmaExtras.PlasmoidHeading {
        position: PlasmaComponents.ToolBar.Footer
        visible: full.signedIn
        contentItem: NowPlayingBar {}
    }
}
