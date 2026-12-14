"""Desktop notifications (the track-change toast)."""

import dbus

from . import APP_NAME


class Notifier:
    def __init__(self, bus):
        self.bus = bus
        self.last_id = 0

    def track(self, title, body, image_uri=""):
        hints = {"transient": dbus.Boolean(True)}
        if image_uri:
            hints["image-path"] = dbus.String(image_uri)
        try:
            proxy = self.bus.get_object("org.freedesktop.Notifications",
                                        "/org/freedesktop/Notifications")
            iface = dbus.Interface(proxy, "org.freedesktop.Notifications")
            # Replace the previous toast instead of stacking them up.
            iface.Notify(APP_NAME, dbus.UInt32(self.last_id), "radio", title, body,
                         dbus.Array([], signature="s"),
                         dbus.Dictionary(hints, signature="sv"), dbus.Int32(6000),
                         reply_handler=self._sent, error_handler=lambda e: None)
        except dbus.DBusException:
            pass

    def _sent(self, nid):
        self.last_id = int(nid)
