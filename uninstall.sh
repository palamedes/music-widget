#!/usr/bin/env bash
# Removes Music Widget. Add --purge to also delete saved keys, settings and cache.
set -uo pipefail

DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}"
PLASMOID_ID="io.github.palamedes.musicwidget"

if [[ "${1:-}" == "--purge" ]]; then
    echo "Removing saved keys from the keyring"
    secret-tool clear application music-widget kind audioaddict-keys 2>/dev/null
    rm -rf "$CONF/music-widget" "$CACHE/music-widget"
fi

echo "Stopping the helper"
systemctl --user disable --now music-widget.service 2>/dev/null

echo "Removing files"
rm -f "$CONF/systemd/user/music-widget.service" \
      "$DATA/dbus-1/services/io.github.palamedes.MusicWidget.service" \
      "$DATA/applications/music-widget.desktop" \
      "$HOME/.local/bin/music-widget-helper"
rm -rf "$DATA/music-widget"
systemctl --user daemon-reload

kpackagetool6 -t Plasma/Applet -r "$PLASMOID_ID" >/dev/null 2>&1 && echo "Removed the Plasma widget"

if [[ "${1:-}" != "--purge" ]]; then
    echo "Kept your keys (in KWallet), settings and cache. Run with --purge to remove them too."
fi
echo "Done. Remove the widget from your desktop if it is still there."
