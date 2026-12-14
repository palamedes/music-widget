"""The helper's brain: account, channel lists, favorites, playback and
now-playing. Network and keyring calls run on worker threads; all state
changes happen on the GLib main loop."""

import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor

from gi.repository import GLib

from . import api, art, secrets, store
from .networks import DEFAULT_QUALITY, NETWORKS, QUALITIES
from .networks import get as get_network
from .notify import Notifier
from .player import Player

log = logging.getLogger(__name__)

CHANNELS_TTL = 24 * 3600   # the channel line-up rarely changes
FAVORITES_TTL = 120        # re-check favorites at most every 2 minutes
MAX_RETRIES = 5

DEFAULT_SETTINGS = {
    "last": None,               # the last channel played (restored at login)
    "volume": 80,
    "quality": DEFAULT_QUALITY,
    "notifications": True,
}


def friendly_error(exc):
    msg = str(exc)
    if isinstance(exc, api.AuthError):
        if "invalid" in msg.lower() and "password" in msg.lower():
            return "Wrong email or password."
        return f"Sign-in was refused: {msg}"
    if isinstance(exc, secrets.KeyringError):
        return f"Couldn't use the keyring: {msg}"
    if isinstance(exc, api.ApiError):
        return f"Couldn't reach the radio service ({msg})."
    return msg or exc.__class__.__name__


def _norm(text):
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


class App:
    def __init__(self, bus):
        saved = store.read_json(store.SETTINGS_FILE, {}) or {}
        self.settings = {**DEFAULT_SETTINGS,
                         **{k: v for k, v in saved.items() if k in DEFAULT_SETTINGS}}
        self.last = self.settings["last"] if isinstance(self.settings["last"], dict) else None
        self.volume = max(0, min(100, int(self.settings["volume"])))
        self.quality = self.settings["quality"] if self.settings["quality"] in QUALITIES \
            else DEFAULT_QUALITY
        self.notifications = bool(self.settings["notifications"])

        self.creds = None
        self.creds_loaded = False
        self.auth_error = ""

        self.status = "stopped"     # stopped | connecting | playing | error
        self.error = ""
        self.buffering = False
        self.track = None

        self.channels = {}          # network -> {"items": [...], "at": time}
        self.favs = {}              # network -> {"ids": [...], "at": time}
        self.icons_cached = set()
        self.serial = 0             # bumped when channel lists/favorites change

        self.pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mw")
        self.player = Player(self._player_event, self.volume)
        self.notifier = Notifier(bus)
        self.control = None
        self.mpris = None

        self._play_token = 0
        self._title_token = 0
        self._urls = []
        self._retries = 0
        self._save_source = None

    # --- plumbing -------------------------------------------------------

    def bg(self, fn, *args, done=None, fail=None):
        """Run fn(*args) on a worker; call done/fail back on the main loop."""
        future = self.pool.submit(fn, *args)

        def deliver():
            exc = future.exception()
            try:
                if exc is None:
                    if done:
                        done(future.result())
                elif fail:
                    fail(exc)
                else:
                    log.warning("background task failed: %s", exc)
            except Exception:
                log.exception("callback failed")
            return False

        future.add_done_callback(lambda _f: GLib.idle_add(deliver))

    def _emit(self, new_track=False):
        if self.control:
            self.control.state_changed()
        if self.mpris:
            self.mpris.changed("PlaybackStatus", "Metadata", "Volume", "CanGoNext",
                               "CanGoPrevious", "CanPlay", "CanPause", new_track=new_track)

    def _save(self):
        self.settings.update(last=self.last, volume=self.volume, quality=self.quality,
                             notifications=self.notifications)
        if self._save_source is None:
            self._save_source = GLib.timeout_add(1000, self._save_now)

    def _save_now(self):
        self._save_source = None
        try:
            store.write_json(store.SETTINGS_FILE, self.settings)
        except OSError as e:
            log.warning("could not save settings: %s", e)
        return False

    def start(self):
        self.load_credentials()

    def shutdown(self):
        if self._save_source is not None:
            GLib.source_remove(self._save_source)
            self._save_now()
        self.player.shutdown()
        self.pool.shutdown(wait=False, cancel_futures=True)

    def state(self):
        c = self.creds or {}
        return {
            "version": 1,
            "ready": self.creds_loaded,
            "loggedIn": bool(self.creds),
            "email": c.get("email", ""),
            "premium": bool(c.get("premium", False)),
            "authError": self.auth_error,
            "status": self.status,
            "buffering": self.buffering,
            "error": self.error,
            "channel": self.last,
            "track": self.track,
            "volume": self.volume,
            "quality": self.quality,
            "qualities": [{"key": k, "label": v} for k, v in QUALITIES.items()],
            "notifications": self.notifications,
            "networks": [{"key": n.key, "name": n.name} for n in NETWORKS.values()],
            "serial": self.serial,
        }

    # --- account --------------------------------------------------------

    def load_credentials(self):
        def done(creds):
            self.creds = creds
            self.creds_loaded = True
            self.auth_error = ""
            self.favs.clear()
            self.serial += 1
            self._emit()
            if creds and self.last:   # so next/previous work straight away
                self.get_channels(self.last["network"], False, lambda r: self._emit())

        def fail(exc):
            self.creds_loaded = True
            self.auth_error = friendly_error(exc)
            self._emit()

        self.bg(secrets.load, done=done, fail=fail)

    def login(self, email, password, reply):
        def work():
            creds = api.authenticate(email.strip(), password)
            secrets.save(creds)
            return creds

        def done(creds):
            self.creds = creds
            self.creds_loaded = True
            self.auth_error = ""
            self.favs.clear()
            self.serial += 1
            self._emit()
            reply({"ok": True, "email": creds["email"], "premium": creds["premium"]})

        self.bg(work, done=done,
                fail=lambda e: reply({"ok": False, "error": friendly_error(e)}))

    def logout(self):
        self.stop()
        self.creds = None
        self.auth_error = ""
        self.favs.clear()
        self.serial += 1
        self.bg(secrets.clear)
        self._emit()

    def _auth_failed(self, exc):
        self.auth_error = ("The radio service no longer accepts the saved sign-in "
                           f"({exc}). Please sign in again.")
        self._emit()

    # --- channels & favorites ---------------------------------------------

    def _load_channels(self, network, refresh):
        path = store.CACHE_DIR / f"channels-{network}.json"
        cached = store.read_json(path)
        fresh = cached and time.time() - cached.get("at", 0) < CHANNELS_TTL
        if cached and fresh and not refresh:
            return cached
        try:
            data = {"at": time.time(), "items": api.channels(network)}
        except api.ApiError:
            if cached:
                return cached     # stale beats nothing
            raise
        store.write_json(path, data)
        return data

    def get_channels(self, network, refresh, reply):
        try:
            get_network(network)
        except ValueError as e:
            reply({"network": network, "channels": [], "favorites": [], "error": str(e)})
            return
        now = time.time()
        have = self.channels.get(network)
        need_channels = refresh or not have or now - have["at"] > CHANNELS_TTL
        fav = self.favs.get(network)
        creds = self.creds
        need_favs = bool(creds) and (refresh or not fav or now - fav["at"] > FAVORITES_TTL)

        def work():
            chans = self._load_channels(network, refresh) if need_channels else None
            fav_error = None
            ids = None
            if need_favs:
                try:
                    ids = api.favorites(network, creds)
                except api.ApiError as e:
                    fav_error = e
            return chans, ids, fav_error

        def done(result):
            chans, ids, fav_error = result
            changed = False
            if chans is not None:
                self.channels[network] = chans
                changed = True
                self._cache_icons(network)
            if ids is not None and creds is self.creds:
                self.favs[network] = {"ids": ids, "at": time.time()}
                changed = True
            error = ""
            if isinstance(fav_error, api.AuthError):
                self._auth_failed(fav_error)
                error = self.auth_error
            elif fav_error:
                error = friendly_error(fav_error)
            if changed and refresh:
                self.serial += 1
                self._emit()
            reply(self._channel_reply(network, error))

        def fail(exc):
            reply(self._channel_reply(network, friendly_error(exc)))

        if not need_channels and not need_favs:
            reply(self._channel_reply(network))
        else:
            self.bg(work, done=done, fail=fail)

    def _channel_reply(self, network, error=""):
        items = (self.channels.get(network) or {}).get("items", [])
        known = {c["id"] for c in items}
        ids = [i for i in (self.favs.get(network) or {}).get("ids", []) if i in known] \
            if self.creds else []
        favset = set(ids)
        out = [{**c, "image": art.cached(c["image"]) or c["image"], "favorite": c["id"] in favset}
               for c in items]
        return {"network": network, "channels": out, "favorites": ids, "error": error}

    def _cache_icons(self, network):
        if network in self.icons_cached:
            return
        self.icons_cached.add(network)
        urls = [c["image"] for c in self.channels[network]["items"] if c.get("image")]
        self.bg(lambda: [art.fetch(u) for u in urls])

    def _find(self, network, channel_id):
        for c in (self.channels.get(network) or {}).get("items", []):
            if c["id"] == channel_id:
                return c
        return None

    def set_favorite(self, network, channel_id, favorite, reply):
        creds = self.creds
        if not creds:
            reply({"ok": False, "error": "Sign in first."})
            return

        def work():
            api.set_favorite(network, creds, channel_id, favorite)
            return api.favorites(network, creds)

        def done(ids):
            self.favs[network] = {"ids": ids, "at": time.time()}
            self.serial += 1
            self._emit()
            reply({"ok": True, **self._channel_reply(network)})

        def fail(exc):
            if isinstance(exc, api.AuthError):
                self._auth_failed(exc)
            reply({"ok": False, "error": friendly_error(exc)})

        self.bg(work, done=done, fail=fail)

    # --- playback -------------------------------------------------------

    def play(self, network, channel_id):
        if not self.creds:
            self.status, self.error = "error", "Sign in first."
            self._emit()
            return
        ch = self._find(network, channel_id)
        if ch is None:
            # Channel list not loaded yet (e.g. right after login): load, then retry once.
            self.get_channels(network, False,
                              lambda r: self._find(network, channel_id) and
                              self.play(network, channel_id))
            return
        self.last = {"network": network, "networkName": NETWORKS[network].name,
                     "id": ch["id"], "key": ch["key"], "name": ch["name"],
                     "image": ch["image"], "imageFile": art.cached(ch["image"]) or ""}
        self._save()
        self._start_stream()

    def resume(self):
        if self.status in ("playing", "connecting"):
            return
        if self.last and self.creds:
            self._start_stream()

    def play_pause(self):
        if self.status in ("playing", "connecting"):
            self.stop()
        else:
            self.resume()

    def stop(self):
        self._play_token += 1
        self._title_token += 1
        self.player.stop()
        self.status, self.error, self.buffering, self.track = "stopped", "", False, None
        self._emit(new_track=True)

    def skip(self, step):
        if not self.last:
            return
        ids = self._skip_list(self.last["network"])
        if len(ids) < 2:
            return
        i = ids.index(self.last["id"]) if self.last["id"] in ids else -1
        self.play(self.last["network"], ids[(i + step) % len(ids)])

    def _skip_list(self, network):
        """Favorites when there are any, else every channel."""
        ids = (self.favs.get(network) or {}).get("ids", []) if self.creds else []
        return ids or [c["id"] for c in (self.channels.get(network) or {}).get("items", [])]

    def can_skip(self):
        return bool(self.last) and len(self._skip_list(self.last["network"])) > 1

    def set_volume(self, volume):
        self.volume = max(0, min(100, int(volume)))
        self.player.set_volume(self.volume)
        self._save()
        self._emit()

    def set_options(self, options):
        restart = False
        q = options.get("quality")
        if q in QUALITIES and q != self.quality:
            self.quality = q
            restart = self.status in ("playing", "connecting")
        if "notifications" in options:
            self.notifications = bool(options["notifications"])
        self._save()
        self._emit()
        if restart:
            self._start_stream()

    def _start_stream(self, retry=False):
        self._play_token += 1
        token = self._play_token
        self._title_token += 1
        if not retry:
            self._retries = 0
        self.status, self.buffering, self.track = "connecting", False, None
        if not retry:
            self.error = ""
        self._emit(new_track=True)
        last, creds, quality = self.last, self.creds, self.quality

        def work():
            urls = api.stream_urls(last["network"], quality, last["key"], creds["listen_key"])
            image = last.get("imageFile") or art.fetch(last["image"])
            return urls, image

        def done(result):
            if token != self._play_token:
                return
            urls, image = result
            if image and self.last is last:
                last["imageFile"] = image
            self._urls = urls[1:]
            try:
                self.player.play(urls[0])
            except RuntimeError as e:
                self._fail(str(e))

        def fail(exc):
            if token != self._play_token:
                return
            if isinstance(exc, api.AuthError):
                self._auth_failed(exc)
                self._fail("The stream refused your listen key. Is Premium active?")
            else:
                self._retry(friendly_error(exc))

        self.bg(work, done=done, fail=fail)

    def _retry(self, reason):
        if self._retries >= MAX_RETRIES:
            self._fail(reason)
            return
        self._retries += 1
        self.player.stop()
        self.status, self.error = "connecting", f"Reconnecting… ({reason})"
        self._emit()
        token = self._play_token

        def again():
            if token == self._play_token and self.status == "connecting":
                self._start_stream(retry=True)
            return False

        GLib.timeout_add_seconds(min(2 ** self._retries, 30), again)

    def _fail(self, message):
        self._play_token += 1
        self.player.stop()
        self.status, self.error, self.buffering = "error", message, False
        self._emit()

    def _player_event(self, name, value):
        active = self.status in ("connecting", "playing")
        if name == "playing":
            if value and self.status == "connecting":
                self.status, self.error, self._retries = "playing", "", 0
                self._emit()
        elif name == "buffering":
            if active and self.buffering != value:
                self.buffering = value
                self._emit()
        elif name == "title":
            if active:
                self._on_title(value)
        elif name == "error":
            if active and self.player.loaded:
                if self._urls:
                    self.player.play(self._urls.pop(0))
                else:
                    self._retry(f"stream error: {value}")
        elif name in ("ended", "died"):
            if active:
                self._retry("the stream dropped" if name == "ended" else "mpv quit")

    # --- now playing ----------------------------------------------------

    def _on_title(self, raw):
        if self.track and self.track.get("raw") == raw:
            return
        artist, sep, title = raw.partition(" - ")
        if not sep:
            artist, title = "", raw
        self._title_token += 1
        self.track = {"raw": raw, "artist": artist.strip(), "title": title.strip(),
                      "art": "", "artFile": ""}
        self._emit(new_track=True)
        self._lookup_art(self._title_token, 0)

    def _lookup_art(self, token, attempt):
        """Match the stream's title to the API's track history to get album art.
        The toast goes out after the first try, with or without art."""
        last, raw = self.last, self.track["raw"]

        def work():
            t = api.now_playing(last["network"], last["id"])
            if not t or not _norm(t["title"]) or _norm(t["title"]) not in _norm(raw):
                return None
            return t, (art.fetch(t["art"]) if t["art"] else "")

        def finish(result):
            if token != self._title_token or not self.track:
                return
            if result:
                t, art_file = result
                self.track.update(artist=t["artist"] or self.track["artist"],
                                  title=t["title"] or self.track["title"],
                                  art=t["art"], artFile=art_file)
                self._emit()
            if attempt == 0:
                self._notify()
            if not result and attempt < 3:
                GLib.timeout_add_seconds(
                    5, lambda: token == self._title_token and
                    self._lookup_art(token, attempt + 1) and False)

        self.bg(work, done=finish, fail=lambda e: finish(None))

    def _notify(self):
        if not self.notifications or not self.track or not self.last:
            return
        t = self.track
        body = "\n".join(x for x in (t.get("artist"),
                                     f"{self.last['name']} · {self.last['networkName']}") if x)
        self.notifier.track(t.get("title") or t["raw"], body,
                            t.get("artFile") or self.last.get("imageFile") or "")
