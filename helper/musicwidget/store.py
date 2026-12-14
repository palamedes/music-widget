"""Small JSON files for settings, last-played channel and caches."""

import json
import os
import tempfile
from pathlib import Path

from . import APP_ID


def _xdg(var, default):
    return Path(os.environ.get(var) or Path.home() / default) / APP_ID


CONFIG_DIR = _xdg("XDG_CONFIG_HOME", ".config")
CACHE_DIR = _xdg("XDG_CACHE_HOME", ".cache")
ART_DIR = CACHE_DIR / "art"
SETTINGS_FILE = CONFIG_DIR / "settings.json"


def read_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
