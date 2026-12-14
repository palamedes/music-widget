"""MPRIS: the standard D-Bus media player interface. It is what makes media
keys, the lock screen and Plasma's Media Player widget work."""

import dbus
import dbus.service

from . import APP_ID, APP_NAME

BUS_NAME = f"org.mpris.MediaPlayer2.{APP_ID.replace('-', '_')}"
PATH = "/org/mpris/MediaPlayer2"
ROOT = "org.mpris.MediaPlayer2"
PLAYER = "org.mpris.MediaPlayer2.Player"
PROPS = "org.freedesktop.DBus.Properties"


class Mpris(dbus.service.Object):
    def __init__(self, bus, app):
        super().__init__(bus, PATH)
        self.app = app
        self.track_no = 0

    # --- properties -----------------------------------------------------

    def _root(self):
        return {
            "CanQuit": False, "CanRaise": False, "HasTrackList": False,
            "CanSetFullscreen": False, "Fullscreen": False,
            "Identity": APP_NAME, "DesktopEntry": APP_ID,
            "SupportedUriSchemes": dbus.Array([], signature="s"),
            "SupportedMimeTypes": dbus.Array([], signature="s"),
        }

    def _player(self):
        a = self.app
        return {
            "PlaybackStatus": "Playing" if a.status in ("playing", "connecting") else "Stopped",
            "Rate": 1.0, "MinimumRate": 1.0, "MaximumRate": 1.0,
            "Volume": dbus.Double(a.volume / 100.0),
            "Position": dbus.Int64(0),
            "Metadata": self.metadata(),
            "CanGoNext": a.can_skip(), "CanGoPrevious": a.can_skip(),
            "CanPlay": a.last is not None, "CanPause": a.last is not None,
            "CanSeek": False, "CanControl": True,
        }

    def metadata(self):
        a = self.app
        md = {"mpris:trackid": dbus.ObjectPath(f"/{APP_ID.replace('-', '_')}/track/{self.track_no}")}
        if a.last:
            channel = f"{a.last['name']} ({a.last['networkName']})"
            t = a.track or {}
            md["xesam:title"] = t.get("title") or a.last["name"]
            md["xesam:artist"] = dbus.Array([t.get("artist") or channel], signature="s")
            md["xesam:album"] = channel
            art = t.get("artFile") or a.last.get("imageFile") or ""
            if art:
                md["mpris:artUrl"] = art
        return dbus.Dictionary(md, signature="sv")

    def _all(self, iface):
        if iface == ROOT:
            return self._root()
        if iface == PLAYER:
            return self._player()
        raise dbus.exceptions.DBusException(f"no interface {iface}",
                                            name="org.freedesktop.DBus.Error.UnknownInterface")

    @dbus.service.method(PROPS, in_signature="ss", out_signature="v")
    def Get(self, iface, prop):
        return self._all(iface)[prop]

    @dbus.service.method(PROPS, in_signature="s", out_signature="a{sv}")
    def GetAll(self, iface):
        return self._all(iface)

    @dbus.service.method(PROPS, in_signature="ssv")
    def Set(self, iface, prop, value):
        if iface == PLAYER and prop == "Volume":
            self.app.set_volume(round(float(value) * 100))

    @dbus.service.signal(PROPS, signature="sa{sv}as")
    def PropertiesChanged(self, iface, changed, invalidated):
        pass

    def changed(self, *names, new_track=False):
        if new_track:
            self.track_no += 1
        props = self._player()
        self.PropertiesChanged(PLAYER, {n: props[n] for n in names}, [])

    # --- root methods ---------------------------------------------------

    @dbus.service.method(ROOT)
    def Raise(self):
        pass

    @dbus.service.method(ROOT)
    def Quit(self):
        pass

    # --- player methods -------------------------------------------------

    @dbus.service.method(PLAYER)
    def Play(self):
        self.app.resume()

    @dbus.service.method(PLAYER)
    def Pause(self):
        self.app.stop()   # live radio: pausing would only build a stale buffer

    @dbus.service.method(PLAYER)
    def PlayPause(self):
        self.app.play_pause()

    @dbus.service.method(PLAYER)
    def Stop(self):
        self.app.stop()

    @dbus.service.method(PLAYER)
    def Next(self):
        self.app.skip(+1)

    @dbus.service.method(PLAYER)
    def Previous(self):
        self.app.skip(-1)

    @dbus.service.method(PLAYER, in_signature="x")
    def Seek(self, offset):
        pass

    @dbus.service.method(PLAYER, in_signature="ox")
    def SetPosition(self, track, position):
        pass

    @dbus.service.method(PLAYER, in_signature="s")
    def OpenUri(self, uri):
        pass

    @dbus.service.signal(PLAYER, signature="x")
    def Seeked(self, position):
        pass
