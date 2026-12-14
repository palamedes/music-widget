# Music Widget: DI.FM & RadioTunes on your KDE Plasma desktop

**A desktop widget for KDE Plasma 6 that plays your [DI.FM](https://www.di.fm) and
[RadioTunes](https://www.radiotunes.com) favorites, so you don't have to keep their
websites open in a browser tab.**

Sign in once with your DI.FM account. Pick DI.FM or RadioTunes and you get your own
favorites list from that site. Click a channel and it plays. The music keeps going in
the background, and your keyboard's media keys control it.

<p align="center">
  <img src="docs/screenshot.png" width="401" alt="Music Widget on a Plasma desktop: DI.FM and RadioTunes tabs, a favorites list with channel art and stars, and a now-playing bar showing the artist, track and album art, with volume and a 320k MP3 quality button">
</p>

> [!IMPORTANT]
> **This is an unofficial, fan-made project.** DI.FM, RadioTunes and AudioAddict (the
> company that runs them) did not make it and do not endorse or support it. It needs a
> **paid DI.FM Premium subscription**: outside their own apps, the streams only play
> with a Premium account.

## What it does

- **Desktop card.** It has tabs for DI.FM and RadioTunes, your favorites from each
  with channel artwork, and a now-playing bar at the bottom.
- **Uses your real account.** You see the favorites you already have on the websites
  and in the phone apps.
- **Star or unstar channels from the widget.** The changes sync to your account, so
  the websites and apps see them too.
- **Background playback.** It plays through [mpv](https://mpv.io). Closing or
  restarting the desktop shell doesn't stop the music.
- **Media keys and Plasma's media controls work.** Play, stop, and next/previous to
  move between your favorites all work. So do the lock screen and Plasma's Media Player
  widget, which show the channel, track and album art.
- **Optional extras, each with its own switch in the widget's settings:**
  - the current artist and track, with album art
  - a small notification toast when the track changes
  - browsing and searching every channel, not just your favorites
  - a stream-quality button (320k MP3, 128k AAC or 64k AAC-HE)
- **Other networks.** The same account also covers RockRadio, JazzRadio,
  ClassicalRadio and ZenRadio, and you can turn on tabs for them in the settings.
- **Picks up where you left off.** After a reboot your last channel is ready, but it
  doesn't play until you press play.

## Requirements

- KDE Plasma 6, developed and tested on Plasma 6.8 (CachyOS, Wayland)
- a DI.FM Premium account that signs in with an **email and password**. If you only
  ever used "Sign in with Google/Facebook/Apple", set a password on your DI.FM account
  first.
- `python3` (3.11 or newer), `mpv`, `secret-tool` (from libsecret), and the Python
  D-Bus and GObject bindings
- a Secret Service keyring for storing the keys. KWallet does this on KDE.

To install the dependencies:

| Distribution | Command |
|---|---|
| Arch, CachyOS, Manjaro | `sudo pacman -S --needed mpv libsecret python-dbus python-gobject` |
| Fedora | `sudo dnf install mpv libsecret python3-dbus python3-gobject` |
| Debian, Ubuntu, KDE neon | `sudo apt install mpv libsecret-tools python3-dbus python3-gi` |

## Install

```sh
git clone https://github.com/palamedes/music-widget.git
cd music-widget
./install.sh
```

The script installs everything for your user only, so it needs no root. It also starts
the background player and sets it to start at every login.

Then add the widget to your desktop:

1. Right-click the desktop and choose **Enter Edit Mode**, or **Add or Manage Widgets…**.
2. Search for **Music Widget** and drag it onto the desktop. You can resize it however
   you like.
3. Sign in on the widget with your DI.FM email and password.

You can also put the widget in a panel. There it shows as an icon that opens the card:
middle-click it to play or stop, and scroll on it to change the volume.

To upgrade, `git pull` and run `./install.sh` again. If the widget still looks old
afterwards, restart Plasma with `systemctl --user restart plasma-plasmashell`.

## Settings

Right-click the widget and choose **Configure Music Widget…**:

| Setting | What it does |
|---|---|
| Tabs | Which networks get a tab. DI.FM and RadioTunes are on by default. |
| Stream quality | 320k MP3 (the default), 128k AAC or 64k AAC-HE |
| Show the current track and album art | Puts the current artist and track in the now-playing bar instead of just the channel name |
| Browse all channels | Adds a Favorites/All switch and search, so you can find and star new channels |
| Quality button | A quick quality picker next to the volume slider |
| Notifications | A small toast when the track changes |
| Account | Shows who is signed in, and has a Sign Out button |

## Terminal commands

The installer adds `music-widget-helper` to `~/.local/bin`:

```sh
music-widget-helper login               # sign in from the terminal instead of the widget
music-widget-helper logout              # sign out and delete the saved keys
music-widget-helper status              # what's playing, connection status
music-widget-helper favorites radiotunes  # list your favorites (di, radiotunes, rockradio, …)
```

## Privacy and security

- **Your password is never saved.** The widget sends it once, over HTTPS, to
  AudioAddict's sign-in API and then forgets it. Only the two keys the API returns are
  kept: an *API key*, which reads and changes your favorites, and a *listen key*, which
  plays the Premium streams. They are stored in your desktop keyring (KWallet), not in
  a file.
- **Other saved files:** your settings (last channel, volume, quality) go in
  `~/.config/music-widget/`. Cached channel lists and artwork go in
  `~/.cache/music-widget/`.
- **Servers it contacts:** only AudioAddict's servers, which are `api.audioaddict.com`,
  `listen.di.fm` and its sister sites, the stream servers, and
  `cdn-images.audioaddict.com` for artwork. It sends no analytics and no telemetry.
- **Signing out** removes the keys from the keyring. If you think a key has leaked,
  change your DI.FM password.

## How it works

The project has two parts:

```
┌──────────────────────┐   D-Bus    ┌──────────────────────────┐   HTTPS   ┌──────────────────┐
│ Plasma widget (QML)  │ ─────────▶ │ music-widget-helper      │ ────────▶ │ AudioAddict API  │
│ plasmoid/            │ ◀───────── │ (Python, systemd --user) │           │ and streams      │
└──────────────────────┘   state    │  ├─ mpv (hidden)         │           └──────────────────┘
                                    │  ├─ MPRIS (media keys)   │
   media keys, lock screen ───────▶ │  └─ notifications        │
                                    └──────────────────────────┘
```

- **`helper/musicwidget/`** is the background player. It talks to the AudioAddict API
  for sign-in, channels, favorites and track history, and stores the keys with
  `secret-tool`. It runs one hidden `mpv` over its JSON IPC socket. It also provides
  [MPRIS](https://specifications.freedesktop.org/mpris-spec/latest/) so media keys work,
  and sends the track-change notifications. It is a `systemd --user` service, and
  D-Bus starts it if it isn't running.
- **`plasmoid/`** is the widget, written in QML. It only shows the helper's state and
  sends it button presses, using the D-Bus interface `io.github.palamedes.MusicWidget1`.

DI.FM and RadioTunes don't publish an API, so the helper uses the same API their own
web player uses. If they change it, the widget may break until it's updated.

## Troubleshooting

- **"The background player isn't running".** Run `systemctl --user start music-widget`.
  To see why it stopped, use `journalctl --user -u music-widget`.
- **A different stream stops when you press play.** DI.FM allows one stream per account
  at a time. Close the web player, or anything else using your account, first.
- **"Wrong email or password".** Check that you can sign in at di.fm with the same
  email and password. "Sign in with Google/Apple" accounts need a password set first.
- **"The stream refused your listen key".** Your Premium subscription may have lapsed.
  Otherwise, sign out and sign in again.
- **A KWallet prompt appears at login.** The helper reads its keys from your wallet.
  If the wallet is locked, KWallet asks you to unlock it.
- **No sound.** The helper's mpv ignores your personal `mpv.conf`, on purpose, and plays
  through your default output device. Check the "music-widget" stream in Plasma's
  audio volume applet.

## Uninstall

```sh
./uninstall.sh           # remove the widget and helper, keep keys/settings
./uninstall.sh --purge   # also delete the saved keys, settings and cache
```

Then remove the widget from your desktop if it's still there.

## License

MIT, see [LICENSE](LICENSE). DI.FM, RadioTunes, RockRadio, JazzRadio, ClassicalRadio
and ZenRadio are trademarks of their owners and are named here only to say what this
project works with.
