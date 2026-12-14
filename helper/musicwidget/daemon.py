"""Runs the helper: owns the D-Bus names and the main loop."""

import logging
import signal
import sys

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

from . import control, mpris
from .app import App

log = logging.getLogger("music-widget")


def run():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()

    app = App(bus)
    app.control = control.Control(bus, app)
    app.mpris = mpris.Mpris(bus, app)
    try:
        names = [dbus.service.BusName(control.BUS_NAME, bus, do_not_queue=True)]
    except dbus.exceptions.NameExistsException:
        print("The Music Widget helper is already running.", file=sys.stderr)
        return 1
    try:
        names.append(dbus.service.BusName(mpris.BUS_NAME, bus, do_not_queue=True))
    except dbus.exceptions.NameExistsException:
        log.warning("another process owns %s; media keys won't reach us", mpris.BUS_NAME)

    loop = GLib.MainLoop()

    def quit_():
        loop.quit()
        return False

    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        GLib.unix_signal_add(GLib.PRIORITY_HIGH, sig, quit_)

    app.start()
    log.info("ready")
    try:
        loop.run()
    finally:
        app.shutdown()
        del names
    return 0
