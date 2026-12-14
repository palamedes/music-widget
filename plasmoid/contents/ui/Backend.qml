/*
 * Talks to the background helper (music-widget-helper) over D-Bus.
 * The helper does the real work; this object mirrors its state and
 * forwards button presses.
 */
import QtQuick
import org.kde.plasma.workspace.dbus as DBus

Item {
    id: backend

    readonly property string service: "io.github.palamedes.MusicWidget"
    readonly property string objectPath: "/io/github/palamedes/MusicWidget"
    readonly property string iface: "io.github.palamedes.MusicWidget1"

    // Mirrored helper state (see helper/musicwidget/app.py: App.state()).
    property var st: ({})
    property bool helperMissing: false

    readonly property bool available: watcher.registered
    readonly property bool ready: !!st.ready
    readonly property bool loggedIn: !!st.loggedIn
    readonly property string email: st.email || ""
    readonly property string authError: st.authError || ""
    readonly property string status: st.status || "stopped"
    readonly property bool active: status === "playing" || status === "connecting"
    readonly property bool buffering: !!st.buffering
    readonly property string error: st.error || ""
    readonly property var channel: st.channel || null
    readonly property var track: st.track || null
    readonly property int volume: st.volume !== undefined ? st.volume : 80
    readonly property string quality: st.quality || "premium_high"
    readonly property var qualities: st.qualities || []
    readonly property int serial: st.serial || 0

    // network key -> {channels: [...], favorites: [ids], error: ""}
    property var channelData: ({})
    property var loading: ({})
    // "network:channelId" -> true while a star change is in flight
    property var pendingFavorites: ({})

    signal stateArrived()
    signal notice(string message)

    DBus.DBusServiceWatcher {
        id: watcher
        busType: DBus.BusType.Session
        watchedService: backend.service
        onRegisteredChanged: {
            if (registered) {
                backend.helperMissing = false
                props.updateAll()
            }
        }
    }

    DBus.Properties {
        id: props
        busType: DBus.BusType.Session
        service: backend.service
        path: backend.objectPath
        iface: backend.iface
        onRefreshed: backend.readState()
        onPropertiesChanged: backend.readState()
    }

    function readState() {
        const raw = props.properties.State
        if (raw === undefined || raw === null) {
            return
        }
        apply(String(raw))
    }

    function apply(json) {
        try {
            st = JSON.parse(json)
            stateArrived()
        } catch (e) {
            console.warn("music-widget: bad state from helper:", e)
        }
    }

    // --- calls ------------------------------------------------------------

    function call(member, args, onOk, onErr) {
        DBus.SessionBus.asyncCall({
            service: service, path: objectPath, iface: iface,
            member: member, arguments: args || [],
        }, reply => {
            if (onOk) {
                onOk(reply.value)
            }
        }, reply => {
            const err = reply && reply.error ? reply.error : null
            const message = err ? err.message : String(reply)
            if (err && /ServiceUnknown|NameHasNoOwner|Spawn/.test(err.name)) {
                helperMissing = true
            }
            console.warn("music-widget:", member, "failed:", message)
            if (onErr) {
                onErr(message)
            }
        })
    }

    function callJson(member, args, onOk, onErr) {
        call(member, args, value => {
            let result = null
            try {
                result = JSON.parse(String(value))
            } catch (e) {
                console.warn("music-widget: bad reply to", member, e)
            }
            if (onOk) {
                onOk(result)
            }
        }, onErr)
    }

    // Starts the helper through D-Bus activation if it isn't running yet.
    function connect() {
        call("GetState", [], value => apply(String(value)))
    }

    function loadChannels(network, refresh) {
        const l = Object.assign({}, loading)
        l[network] = true
        loading = l
        callJson("GetChannels", [network, !!refresh], result => {
            setLoading(network, false)
            if (result) {
                storeChannels(result)
            }
        }, message => {
            setLoading(network, false)
            storeChannels({network: network, channels: [], favorites: [], error: message})
        })
    }

    function setLoading(network, value) {
        const l = Object.assign({}, loading)
        l[network] = value
        loading = l
    }

    function storeChannels(result) {
        const d = Object.assign({}, channelData)
        d[result.network] = result
        channelData = d
    }

    function play(network, channelId) { call("Play", [network, Math.round(channelId)]) }
    function stop() { call("Stop") }
    function playPause() { call("PlayPause") }
    function skip(step) { call("Skip", [Math.round(step)]) }
    function setVolume(v) { call("SetVolume", [Math.round(Math.max(0, Math.min(100, v)))]) }
    function logout() { call("Logout") }

    function setOptions(options) {
        call("SetOptions", [JSON.stringify(options)])
    }

    function isFavoritePending(network, channelId) {
        return !!pendingFavorites[network + ":" + channelId]
    }

    function setPending(network, channelId, value) {
        const p = Object.assign({}, pendingFavorites)
        if (value) {
            p[network + ":" + channelId] = true
        } else {
            delete p[network + ":" + channelId]
        }
        pendingFavorites = p
    }

    function setFavorite(network, channelId, favorite) {
        if (isFavoritePending(network, channelId)) {
            return
        }
        setPending(network, channelId, true)
        callJson("SetFavorite", [network, Math.round(channelId), !!favorite], result => {
            setPending(network, channelId, false)
            if (result && result.ok) {
                storeChannels(result)
            } else {
                notice(result && result.error ? result.error : i18n("Couldn't change the favorite."))
            }
        }, message => {
            setPending(network, channelId, false)
            notice(message)
        })
    }

    function login(email, password, onDone) {
        callJson("Login", [email, password], result => onDone(result || {ok: false, error: "No reply"}),
                 message => onDone({ok: false, error: message}))
    }

    Component.onCompleted: connect()
}
