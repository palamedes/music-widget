"""Downloads channel icons and album art into ~/.cache so notifications and
media controls can show them (they need local files)."""

import hashlib
import urllib.request

from .api import USER_AGENT
from .store import ART_DIR

MAX_BYTES = 4 * 1024 * 1024


def cached(url):
    """file:// URI if this image is already on disk, else None."""
    p = _path(url)
    return p.as_uri() if p and p.exists() else None


def fetch(url):
    """Download (if needed) and return a file:// URI, or "" on failure."""
    p = _path(url)
    if not p:
        return ""
    if p.exists():
        return p.as_uri()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES or not data:
            return ""
        ART_DIR.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".part")
        tmp.write_bytes(data)
        tmp.replace(p)
        return p.as_uri()
    except (OSError, ValueError):
        return ""


def _path(url):
    if not url or not url.startswith("https://"):
        return None
    ext = ".jpg" if ".jpg" in url.lower() or ".jpeg" in url.lower() else ".png"
    return ART_DIR / (hashlib.sha1(url.encode()).hexdigest() + ext)
