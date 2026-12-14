/* Sign-in form. The password goes straight to AudioAddict through the
   helper and is never written anywhere. */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.extras as PlasmaExtras
import org.kde.kirigami as Kirigami

PlasmaComponents.ScrollView {
    id: login

    readonly property var backend: root.backend
    property bool busy: false
    property string message: ""

    function submit() {
        if (busy || !email.text.trim() || !password.text) {
            return
        }
        busy = true
        message = ""
        backend.login(email.text.trim(), password.text, result => {
            busy = false
            password.text = ""
            if (!result.ok) {
                message = result.error || i18n("Sign-in failed.")
            }
        })
    }

    contentWidth: availableWidth
    PlasmaComponents.ScrollBar.horizontal.policy: PlasmaComponents.ScrollBar.AlwaysOff

    ColumnLayout {
        width: login.availableWidth
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Icon {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Kirigami.Units.iconSizes.huge
            Layout.preferredHeight: Kirigami.Units.iconSizes.huge
            source: "radio"
        }

        Kirigami.Heading {
            Layout.fillWidth: true
            level: 2
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: i18n("Sign in to DI.FM / RadioTunes")
        }

        PlasmaComponents.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            horizontalAlignment: Text.AlignHCenter
            opacity: 0.8
            text: i18n("Use the email and password of your DI.FM account. The same account works for RadioTunes, RockRadio, JazzRadio, ClassicalRadio and ZenRadio. A Premium subscription is required.")
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            type: Kirigami.MessageType.Error
            text: login.message || login.backend.authError
            visible: text.length > 0
        }

        PlasmaComponents.TextField {
            id: email
            Layout.fillWidth: true
            placeholderText: i18n("Email")
            text: login.backend.email
            enabled: !login.busy
            inputMethodHints: Qt.ImhEmailCharactersOnly | Qt.ImhNoAutoUppercase
            onAccepted: password.forceActiveFocus()
        }

        PlasmaExtras.PasswordField {
            id: password
            Layout.fillWidth: true
            placeholderText: i18n("Password")
            enabled: !login.busy
            onAccepted: login.submit()
        }

        PlasmaComponents.Button {
            Layout.alignment: Qt.AlignHCenter
            icon.name: "go-next"
            text: login.busy ? i18n("Signing in…") : i18n("Sign In")
            enabled: !login.busy && email.text.trim().length > 0 && password.text.length > 0
            onClicked: login.submit()
        }

        PlasmaComponents.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            horizontalAlignment: Text.AlignHCenter
            font: Kirigami.Theme.smallFont
            opacity: 0.6
            text: i18n("Your password is sent only to AudioAddict (the company behind these stations) and is never saved. The widget keeps just your account's API and listen keys, in your KWallet keyring.")
        }

        PlasmaComponents.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            horizontalAlignment: Text.AlignHCenter
            font: Kirigami.Theme.smallFont
            opacity: 0.6
            text: i18n("Unofficial: not made or endorsed by DI.FM, RadioTunes or AudioAddict.")
        }
    }
}
