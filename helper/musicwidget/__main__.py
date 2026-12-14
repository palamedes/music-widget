"""music-widget-helper: the background player, plus a few terminal commands.

  music-widget-helper daemon              run the helper (systemd does this)
  music-widget-helper login               sign in from the terminal
  music-widget-helper logout              forget the saved keys
  music-widget-helper status              what the helper is doing
  music-widget-helper favorites [NETWORK] list your favorites (default: di)
"""

import getpass
import json
import sys


def _helper():
    """A proxy for the running helper, or None."""
    try:
        import dbus
        from . import control
        bus = dbus.SessionBus()
        if not bus.name_has_owner(control.BUS_NAME):
            return None
        return dbus.Interface(bus.get_object(control.BUS_NAME, control.PATH), control.IFACE)
    except Exception:
        return None


def cmd_login():
    from . import api, secrets
    from .app import friendly_error
    email = input("DI.FM / RadioTunes email: ").strip()
    password = getpass.getpass("Password (not stored): ")
    try:
        creds = api.authenticate(email, password)
        secrets.save(creds)
    except Exception as e:
        print(f"Sign-in failed: {friendly_error(e)}", file=sys.stderr)
        return 1
    finally:
        del password
    print(f"Signed in as {creds['email']}. Keys saved to your keyring.")
    if not creds["premium"]:
        print("Note: this account doesn't look like Premium; the streams may refuse to play.")
    helper = _helper()
    if helper:
        helper.ReloadCredentials()
    return 0


def cmd_logout():
    from . import secrets
    helper = _helper()
    if helper:
        helper.Logout()
    else:
        secrets.clear()
    print("Signed out; saved keys removed from your keyring.")
    return 0


def cmd_status():
    helper = _helper()
    if not helper:
        print("The helper is not running.")
        return 1
    state = json.loads(str(helper.GetState()))
    state.pop("qualities", None)
    state.pop("networks", None)
    print(json.dumps(state, indent=2))
    return 0


def cmd_favorites(network="di"):
    from . import api, secrets
    from .app import friendly_error
    creds = secrets.load()
    if not creds:
        print("Not signed in. Run: music-widget-helper login", file=sys.stderr)
        return 1
    try:
        names = {c["id"]: c["name"] for c in api.channels(network)}
        ids = api.favorites(network, creds)
    except Exception as e:
        print(friendly_error(e), file=sys.stderr)
        return 1
    print(f"{len(ids)} favorites on {network}:")
    for i in ids:
        print("  " + names.get(i, f"(channel {i})"))
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    cmd = args.pop(0) if args else "daemon"
    if cmd == "daemon":
        from .daemon import run
        return run()
    commands = {"login": cmd_login, "logout": cmd_logout, "status": cmd_status,
                "favorites": cmd_favorites}
    if cmd not in commands:
        print(__doc__.strip())
        return 0 if cmd in ("-h", "--help", "help") else 2
    try:
        return commands[cmd](*args)
    except (KeyboardInterrupt, EOFError):
        print()
        return 130


if __name__ == "__main__":
    sys.exit(main())
