"""The D-Bus interface the Plasma widget talks to. Everything is passed as
JSON strings so the QML side stays simple.

The widget watches one property, State (a JSON object), which is announced
with PropertiesChanged whenever anything the widget shows changes."""

import json

import dbus
import dbus.service

BUS_NAME = "io.github.palamedes.MusicWidget"
PATH = "/io/github/palamedes/MusicWidget"
IFACE = "io.github.palamedes.MusicWidget1"
PROPS = "org.freedesktop.DBus.Properties"


class Control(dbus.service.Object):
    def __init__(self, bus, app):
        super().__init__(bus, PATH)
        self.app = app

    # --- properties -----------------------------------------------------

    def _props(self, iface):
        if iface != IFACE:
            raise dbus.exceptions.DBusException(
                f"no interface {iface}", name="org.freedesktop.DBus.Error.UnknownInterface")
        return {"State": json.dumps(self.app.state())}

    @dbus.service.method(PROPS, in_signature="ss", out_signature="v")
    def Get(self, iface, prop):
        return self._props(iface)[prop]

    @dbus.service.method(PROPS, in_signature="s", out_signature="a{sv}")
    def GetAll(self, iface):
        return self._props(iface)

    @dbus.service.method(PROPS, in_signature="ssv")
    def Set(self, iface, prop, value):
        raise dbus.exceptions.DBusException(
            "read-only", name="org.freedesktop.DBus.Error.PropertyReadOnly")

    @dbus.service.signal(PROPS, signature="sa{sv}as")
    def PropertiesChanged(self, iface, changed, invalidated):
        pass

    def state_changed(self):
        self.PropertiesChanged(IFACE, self._props(IFACE), [])

    # --- methods --------------------------------------------------------

    @dbus.service.method(IFACE, out_signature="s")
    def GetState(self):
        return json.dumps(self.app.state())

    @dbus.service.method(IFACE, in_signature="sb", out_signature="s",
                         async_callbacks=("ok", "err"))
    def GetChannels(self, network, refresh, ok, err):
        """{"network", "channels": [...], "favorites": [ids], "error"}"""
        self.app.get_channels(str(network), bool(refresh), lambda r: ok(json.dumps(r)))

    @dbus.service.method(IFACE, in_signature="si")
    def Play(self, network, channel_id):
        self.app.play(str(network), int(channel_id))

    @dbus.service.method(IFACE)
    def Stop(self):
        self.app.stop()

    @dbus.service.method(IFACE)
    def PlayPause(self):
        self.app.play_pause()

    @dbus.service.method(IFACE, in_signature="i")
    def Skip(self, step):
        self.app.skip(int(step))

    @dbus.service.method(IFACE, in_signature="i")
    def SetVolume(self, volume):
        self.app.set_volume(int(volume))

    @dbus.service.method(IFACE, in_signature="sib", out_signature="s",
                         async_callbacks=("ok", "err"))
    def SetFavorite(self, network, channel_id, favorite, ok, err):
        self.app.set_favorite(str(network), int(channel_id), bool(favorite),
                              lambda r: ok(json.dumps(r)))

    @dbus.service.method(IFACE, in_signature="ss", out_signature="s",
                         async_callbacks=("ok", "err"))
    def Login(self, email, password, ok, err):
        self.app.login(str(email), str(password), lambda r: ok(json.dumps(r)))

    @dbus.service.method(IFACE)
    def Logout(self):
        self.app.logout()

    @dbus.service.method(IFACE)
    def ReloadCredentials(self):
        self.app.load_credentials()

    @dbus.service.method(IFACE, in_signature="s")
    def SetOptions(self, options_json):
        try:
            options = json.loads(str(options_json))
        except ValueError:
            return
        if isinstance(options, dict):
            self.app.set_options(options)
