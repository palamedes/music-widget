"""Client for the AudioAddict API that DI.FM, RadioTunes and their sister
sites use. It is unofficial and undocumented, so everything here mirrors
what their own web player does."""

import json
import urllib.error
import urllib.parse
import urllib.request

from . import __version__
from .networks import get as get_network

API = "https://api.audioaddict.com/v1"
USER_AGENT = f"music-widget/{__version__}"
TIMEOUT = 20


class ApiError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class AuthError(ApiError):
    """Wrong email/password, or the saved keys stopped working."""


def _request(method, url, params=None, form=None):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    data = urllib.parse.urlencode(form).encode() if form is not None else None
    if data is None and method in ("POST", "PUT", "DELETE"):
        data = b""   # an explicit empty body, so a Content-Length is sent
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("User-Agent", USER_AGENT)
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read()
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace").strip()[:200]
        cls = AuthError if e.code in (401, 403) else ApiError
        raise cls(text or f"HTTP {e.code}", e.code) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        reason = getattr(e, "reason", e)
        raise ApiError(f"network error: {reason}") from None
    if not body.strip():
        return None
    try:
        return json.loads(body)
    except ValueError:
        return body.decode(errors="replace")


def _text(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        cls = AuthError if e.code in (401, 403) else ApiError
        raise cls(f"HTTP {e.code} for stream playlist", e.code) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ApiError(f"network error: {getattr(e, 'reason', e)}") from None


# --- account -------------------------------------------------------------

def authenticate(email, password, network="di"):
    """Sign in. Returns the keys we keep; the password itself is not kept."""
    member = _request("POST", f"{API}/{network}/members/authenticate",
                      form={"username": email, "password": password})
    if not isinstance(member, dict) or not member.get("api_key"):
        raise AuthError("unexpected sign-in response")
    return {
        "member_id": member["id"],
        "api_key": member["api_key"],
        "listen_key": member.get("listen_key", ""),
        "email": member.get("email") or email,
        "premium": is_premium(member),
    }


def is_premium(member):
    """Best guess from the member record; the streams are the real test."""
    if str(member.get("user_type", "")).lower() == "premium":
        return True
    return any(sub.get("status") in ("active", "trialing", "past_due")
               for sub in member.get("subscriptions") or [])


# --- channels ------------------------------------------------------------

def channels(network):
    get_network(network)
    data = _request("GET", f"{API}/{network}/channels")
    out = []
    for c in data or []:
        images = c.get("images") or {}
        out.append({
            "id": c["id"],
            "key": c["key"],
            "name": c.get("name") or c["key"],
            "description": c.get("description_short") or "",
            # A few channels lack some image kinds, so fall back in order.
            "image": image_url(images.get("default") or images.get("square")
                               or images.get("compact") or images.get("vertical")
                               or c.get("asset_url"), 128),
        })
    out.sort(key=lambda c: c["name"].lower())
    return out


def image_url(template, size):
    """Turn the API's '//host/x.png{?size,height,...}' into a sized https URL."""
    if not template:
        return ""
    url = template.split("{", 1)[0]
    if url.startswith("//"):
        url = "https:" + url
    return f"{url}?size={size}x{size}"


# --- favorites -----------------------------------------------------------

def favorites(network, creds):
    """Favorite channel ids in the member's own order."""
    data = _request(
        "GET", f"{API}/{network}/members/{creds['member_id']}/favorites/channels",
        params={"api_key": creds["api_key"]})
    items = data if isinstance(data, list) else []
    items = sorted(items, key=lambda f: f.get("position") or 0)
    return [f["channel_id"] for f in items if "channel_id" in f]


def set_favorite(network, creds, channel_id, favorite):
    _request("POST" if favorite else "DELETE",
             f"{API}/{network}/members/{creds['member_id']}"
             f"/favorites/channel/{int(channel_id)}",
             params={"api_key": creds["api_key"]})


# --- now playing ---------------------------------------------------------

def now_playing(network, channel_id):
    """The current track on a channel, or None. Includes album art if any."""
    data = _request("GET", f"{API}/{network}/track_history/channel/{int(channel_id)}")
    for t in data or []:
        if t.get("type") == "track":
            return {
                "artist": t.get("display_artist") or t.get("artist") or "",
                "title": t.get("display_title") or t.get("title") or "",
                "art": image_url(t.get("art_url"), 300),
                "started": t.get("started") or 0,
                "length": t.get("length") or t.get("duration") or 0,
            }
    return None


# --- streams -------------------------------------------------------------

def stream_urls(network, quality, channel_key, listen_key):
    """Stream URLs for a channel, primary first, with the listen key on."""
    net = get_network(network)
    pls = _text(f"{net.listen_base}/{quality}/{urllib.parse.quote(channel_key)}.pls"
                f"?listen_key={urllib.parse.quote(listen_key)}")
    urls = []
    for line in pls.splitlines():
        name, _, value = line.partition("=")
        if name.strip().lower().startswith("file") and value.strip():
            urls.append(value.strip())
    if not urls:
        raise ApiError("the stream playlist was empty")
    # The playlist may or may not carry the key already; make sure it does.
    fixed = []
    for u in urls:
        if listen_key and listen_key not in u:
            u += ("&" if "?" in u else "?") + listen_key
        fixed.append(u)
    return fixed
