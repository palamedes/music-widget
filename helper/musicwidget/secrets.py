"""Keeps the account keys (never the password) in the desktop keyring:
KWallet on KDE, or any other Secret Service keyring, via `secret-tool`."""

import json
import shutil
import subprocess

ATTRS = ["application", "music-widget", "kind", "audioaddict-keys"]
LABEL = "Music Widget: AudioAddict account keys"


class KeyringError(Exception):
    pass


def _tool():
    path = shutil.which("secret-tool")
    if not path:
        raise KeyringError("secret-tool is missing (install the libsecret package)")
    return path


def save(creds):
    keep = {k: creds[k] for k in ("member_id", "api_key", "listen_key", "email", "premium")
            if k in creds}
    r = subprocess.run([_tool(), "store", f"--label={LABEL}", *ATTRS],
                       input=json.dumps(keep), text=True, capture_output=True, timeout=120)
    if r.returncode != 0:
        raise KeyringError(r.stderr.strip() or "could not save to the keyring")


def load():
    """The saved keys, or None if there are none."""
    r = subprocess.run([_tool(), "lookup", *ATTRS], text=True, capture_output=True,
                       timeout=120)
    if r.returncode != 0 or not r.stdout.strip():
        return None
    try:
        creds = json.loads(r.stdout)
    except ValueError:
        return None
    return creds if creds.get("api_key") and creds.get("member_id") else None


def clear():
    subprocess.run([_tool(), "clear", *ATTRS], capture_output=True, timeout=120)
