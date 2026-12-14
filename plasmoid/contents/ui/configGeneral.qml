import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

import "networks.js" as Networks

KCM.SimpleKCM {
    id: page

    property var cfg_networks: []
    property string cfg_quality
    property alias cfg_showNowPlaying: showNowPlaying.checked
    property alias cfg_trackNotifications: trackNotifications.checked
    property alias cfg_browseAll: browseAll.checked
    property alias cfg_showQualityPicker: showQualityPicker.checked

    Backend {
        id: backend
    }

    Kirigami.FormLayout {
        Repeater {
            model: Networks.all
            QQC2.CheckBox {
                required property var modelData
                required property int index
                Kirigami.FormData.label: index === 0 ? i18n("Tabs:") : ""
                text: modelData.name
                checked: page.cfg_networks.indexOf(modelData.key) >= 0
                onToggled: {
                    const on = Networks.all.map(n => n.key).filter(k =>
                        k === modelData.key ? checked : page.cfg_networks.indexOf(k) >= 0)
                    page.cfg_networks = on
                }
            }
        }

        QQC2.ComboBox {
            Kirigami.FormData.label: i18n("Stream quality:")
            model: Networks.qualities
            textRole: "label"
            valueRole: "key"
            currentIndex: Math.max(0, Networks.qualities.findIndex(q => q.key === page.cfg_quality))
            onActivated: page.cfg_quality = currentValue
        }

        Item {
            Kirigami.FormData.isSection: true
        }

        QQC2.CheckBox {
            id: showNowPlaying
            Kirigami.FormData.label: i18n("On the card:")
            text: i18n("Show the current track and album art")
        }
        QQC2.CheckBox {
            id: browseAll
            text: i18n("Browse all channels, not just favorites")
        }
        QQC2.CheckBox {
            id: showQualityPicker
            text: i18n("Quality button next to the volume")
        }

        QQC2.CheckBox {
            id: trackNotifications
            Kirigami.FormData.label: i18n("Notifications:")
            text: i18n("Pop up a notification when the track changes")
        }

        Item {
            Kirigami.FormData.isSection: true
        }

        QQC2.Label {
            Kirigami.FormData.label: i18n("Account:")
            text: !backend.available ? i18n("The background player isn't running")
                : backend.loggedIn ? i18n("Signed in as %1", backend.email)
                                   : i18n("Not signed in (sign in on the widget)")
        }
        QQC2.Button {
            visible: backend.loggedIn
            icon.name: "system-log-out"
            text: i18n("Sign Out")
            onClicked: backend.logout()
        }
        QQC2.Label {
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
            wrapMode: Text.Wrap
            font: Kirigami.Theme.smallFont
            opacity: 0.7
            text: i18n("Signing out removes the saved keys from your keyring. Your password is never stored.")
        }
    }
}
