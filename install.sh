#!/usr/bin/env bash
# Installs Music Widget for the current user only. No root needed.
#   ./install.sh            install or upgrade
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}"
APPDIR="$DATA/music-widget"
BIN="$HOME/.local/bin"
UNITDIR="$CONF/systemd/user"
DBUSDIR="$DATA/dbus-1/services"
APPSDIR="$DATA/applications"
PLASMOID_ID="io.github.palamedes.musicwidget"

say() { printf '\033[1m==> %s\033[0m\n' "$*"; }
die() { printf '\033[31mError:\033[0m %s\n' "$*" >&2; exit 1; }

# --- dependencies ---------------------------------------------------------
missing=()
command -v python3 >/dev/null || missing+=("python3")
command -v mpv >/dev/null || missing+=("mpv")
command -v secret-tool >/dev/null || missing+=("secret-tool (libsecret)")
command -v kpackagetool6 >/dev/null || missing+=("kpackagetool6 (KDE Plasma 6)")
if command -v python3 >/dev/null; then
    python3 -c 'import dbus, dbus.mainloop.glib' 2>/dev/null || missing+=("python dbus bindings")
    python3 -c 'import gi; from gi.repository import GLib' 2>/dev/null || missing+=("python GObject bindings")
fi
if ((${#missing[@]})); then
    echo "Missing: ${missing[*]}" >&2
    cat >&2 <<'EOF'

Install them with your package manager, for example:
  Arch / CachyOS / Manjaro:  sudo pacman -S --needed mpv libsecret python-dbus python-gobject
  Fedora:                    sudo dnf install mpv libsecret python3-dbus python3-gobject
  Debian / Ubuntu / KDE neon: sudo apt install mpv libsecret-tools python3-dbus python3-gi
EOF
    exit 1
fi

# --- helper ---------------------------------------------------------------
say "Installing the background helper to $APPDIR"
mkdir -p "$APPDIR" "$BIN" "$UNITDIR" "$DBUSDIR" "$APPSDIR"
rm -rf "$APPDIR/musicwidget"
cp -r "$HERE/helper/musicwidget" "$APPDIR/"
find "$APPDIR" -name '__pycache__' -prune -exec rm -rf {} +

cat > "$BIN/music-widget-helper" <<EOF
#!/bin/sh
# Music Widget helper (installed by $HERE/install.sh)
PYTHONPATH="$APPDIR" exec python3 -P -m musicwidget "\$@"
EOF
chmod +x "$BIN/music-widget-helper"

for f in music-widget.service:"$UNITDIR" io.github.palamedes.MusicWidget.service:"$DBUSDIR" \
         music-widget.desktop:"$APPSDIR"; do
    name="${f%%:*}"; dest="${f#*:}"
    sed "s|@BIN@|$BIN|g" "$HERE/packaging/$name.in" > "$dest/$name"
done

# --- widget ---------------------------------------------------------------
say "Installing the Plasma widget ($PLASMOID_ID)"
if kpackagetool6 -t Plasma/Applet -l 2>/dev/null | grep -qx "$PLASMOID_ID"; then
    kpackagetool6 -t Plasma/Applet -u "$HERE/plasmoid" >/dev/null
else
    kpackagetool6 -t Plasma/Applet -i "$HERE/plasmoid" >/dev/null
fi

# --- start ----------------------------------------------------------------
say "Starting the helper (and at every login from now on)"
systemctl --user daemon-reload
systemctl --user enable music-widget.service >/dev/null 2>&1
systemctl --user restart music-widget.service

cat <<EOF

Done. To put it on your desktop:
  right-click the desktop > Enter Edit Mode (or "Add or Manage Widgets…"),
  search for "Music Widget" and drag it onto the desktop.

Then sign in on the widget with your DI.FM email and password
(or run:  music-widget-helper login).

If you upgraded and the widget still looks old, restart Plasma:
  systemctl --user restart plasma-plasmashell
EOF
