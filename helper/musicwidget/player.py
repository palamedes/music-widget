"""Runs one hidden mpv and drives it over mpv's JSON IPC socket."""

import json
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path

from gi.repository import GLib

from . import APP_ID


def _socket_path():
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/{APP_ID}-{os.getuid()}"
    Path(run).mkdir(parents=True, exist_ok=True)
    return str(Path(run) / f"{APP_ID}-mpv.sock")


class Player:
    """Emits on_event(name, value) for: "playing" (bool), "buffering" (bool),
    "title" (ICY stream title), "error" (message), "ended" (reason), "died"."""

    OBSERVE = {1: "metadata", 2: "core-idle", 3: "idle-active", 4: "paused-for-cache"}

    def __init__(self, on_event, volume=80):
        self.on_event = on_event
        self.volume = volume
        self.path = _socket_path()
        self.proc = None
        self.sock = None
        self.watch = None
        self.buf = b""
        self.loaded = False   # a stream is loaded (not idle)

    # --- process --------------------------------------------------------

    def _ensure(self):
        if self.proc and self.proc.poll() is None and self.sock:
            return
        self._teardown()
        mpv = shutil.which("mpv")
        if not mpv:
            raise RuntimeError("mpv is not installed")
        try:
            os.unlink(self.path)
        except FileNotFoundError:
            pass
        self.proc = subprocess.Popen(
            [mpv, "--idle=yes", "--no-video", "--no-terminal", "--no-config",
             "--load-scripts=no", "--ytdl=no", "--input-default-bindings=no",
             f"--input-ipc-server={self.path}", f"--audio-client-name={APP_ID}",
             "--title=Music Widget", f"--volume={self.volume}",
             "--network-timeout=20", "--cache=yes", "--demuxer-readahead-secs=10"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.monotonic() + 5
        while True:
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(self.path)
                break
            except OSError:
                s.close()
                if time.monotonic() > deadline or self.proc.poll() is not None:
                    self._teardown()
                    raise RuntimeError("mpv did not start")
                time.sleep(0.05)
        self.sock = s
        self.buf = b""
        self.watch = GLib.io_add_watch(s.fileno(), GLib.PRIORITY_DEFAULT,
                                       GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR,
                                       self._readable)
        for pid, name in self.OBSERVE.items():
            self._send("observe_property", pid, name)

    def _teardown(self):
        if self.watch:
            GLib.source_remove(self.watch)
            self.watch = None
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
        self.loaded = False

    def shutdown(self):
        if self.sock:
            try:
                self._send("quit")
            except OSError:
                pass
        self._teardown()

    # --- commands -------------------------------------------------------

    def _send(self, *command):
        self.sock.sendall(json.dumps({"command": list(command)}).encode() + b"\n")

    def play(self, url):
        self._ensure()
        self.loaded = True
        self._send("loadfile", url, "replace")

    def stop(self):
        self.loaded = False
        if self.sock:
            self._send("stop")

    def set_volume(self, volume):
        self.volume = max(0, min(100, int(volume)))
        if self.sock:
            self._send("set_property", "volume", self.volume)

    # --- events ---------------------------------------------------------

    def _readable(self, fd, cond):
        try:
            chunk = self.sock.recv(65536) if cond & GLib.IO_IN else b""
        except OSError:
            chunk = b""
        if not chunk:
            self.watch = None
            self._teardown()
            self.on_event("died", None)
            return False
        self.buf += chunk
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            self._handle(msg)
        return True

    def _handle(self, msg):
        ev = msg.get("event")
        if ev == "property-change":
            name, data = msg.get("name"), msg.get("data")
            if name == "metadata" and isinstance(data, dict):
                title = data.get("icy-title") or data.get("icy-title".upper())
                if title:
                    self.on_event("title", title.strip())
            elif name == "core-idle" and data is not None:
                self.on_event("playing", self.loaded and not data)
            elif name == "paused-for-cache" and data is not None:
                self.on_event("buffering", bool(data))
        elif ev == "end-file":
            reason = msg.get("reason")
            if reason == "error":
                self.on_event("error", msg.get("file_error") or "playback error")
            elif reason == "eof":
                self.on_event("ended", reason)
