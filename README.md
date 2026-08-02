# l5p-kbl — Lenovo Legion 5 Pro keyboard backlight control

Controls the four-zone RGB keyboard backlight of the Lenovo Legion 5 Pro over
USB HID, with a D-Bus system service, a command line tool and an optional
GNOME tray daemon that follows Night Light.

Fork of [imShara/l5p-kbl](https://github.com/imShara/l5p-kbl) (Shara, 2021,
MIT). The USB payload format and the original controller code come from there;
the D-Bus service, the tray daemon and the Debian packaging were added here.
See [LICENSE](LICENSE).

## Hardware

| | |
|---|---|
| Vendor ID | `0x048d` (Integrated Technology Express) |
| Product IDs tried | `0xc965`, `0xc975`, `0xc995` |
| Tested on | **`0xc965` only** — Legion 5 Pro 2021 (Gen 6), Ryzen 7 5800H |
| Zones | 4, RGB, brightness 1–2 |
| Effects | `static`, `breath`, `wave`, `hue`, `off` |

`0xc975` and `0xc995` are carried over from upstream and from this project's
earlier udev rule; neither has been verified on real hardware. Other Legion
models use different product IDs. If none of the built-in IDs match, the tool
prints every `048d:*` device on your bus — pass one with `--product-id` or
`L5P_KBL_PRODUCT_ID`, and please report what worked as an issue.

## Installation

From the `.deb`:

```bash
sudo apt install ./l5p-kbl_1.0.0_all.deb ./l5p-kbl-tray_1.0.0_all.deb
```

`l5p-kbl` contains the CLI, the D-Bus service, its systemd unit, the D-Bus
policy and the udev rule. `l5p-kbl-tray` adds the GNOME tray daemon and its
autostart entry; it is split off because the tray pulls in the whole GTK
dependency chain that the service does not need.

The service is D-Bus activated — there is nothing to enable, it starts on the
first request and the udev rule lets the user at the seat drive the device
directly.

## Building from source

```bash
sudo apt install debhelper devscripts dh-python python3-all lintian
dpkg-buildpackage -us -uc -b
```

The result lands in the parent directory. This is a native Debian package
(`3.0 (native)`); there is no separate upstream tarball.

## Command line

```bash
l5p-kbl static ff0000              # one color for all four zones
l5p-kbl static ff0000 00ff00       # zone 1 red, zones 2-4 green
l5p-kbl breath 00ff00 --speed 3
l5p-kbl wave ltr --speed 2
l5p-kbl hue --speed 4
l5p-kbl off
```

Fewer than four colors means "one color for the rest": the last one is
repeated across the remaining zones.

Colors take three notations, each with exactly three components:

| Notation | Example | Range |
|---|---|---|
| Hex | `ff0000` | `00`–`ff` |
| RGB | `255,0,0` | 0–255, integers |
| HSV | `0,1.0,1.0` | 0–1, written with a decimal point |

RGB and HSV are told apart by the decimal point, so `0,1,1` is RGB (almost
black) while `0,1.0,1.0` is HSV (pure red).

Options: `--brightness 1|2`, `--speed 1..4` (animated effects),
`--product-id 0xXXXX` (repeatable, overrides the built-in ID list).

## D-Bus service

The service owns `org.l5p.KBLight` on the system bus and exposes a single
method, which is also how the tray drives the light:

```
org.l5p.KBLight.SetLight(a{sv} params) -> b
```

`params` accepts `effect` (string), `colors` (array of strings), `speed`
(uint32), `brightness` (uint32) and `wave_direction` (string, `ltr`/`rtl`).
It returns `false` and logs the reason if the input is rejected or the device
cannot be reached. From a shell:

```bash
gdbus call --system --dest org.l5p.KBLight --object-path /org/l5p/KBLight \
  --method org.l5p.KBLight.SetLight \
  "{'effect': <'static'>, 'colors': <['8b0000']>}"
```

## Tray daemon

`l5p-kbl-tray` watches whether GNOME Night Light is *currently active* and
tints the keyboard accordingly:

- **Night Light active** → fade to dark red (`#8b0000`)
- **Night Light inactive** → fade to black, then off

The fade is 24 steps with smooth-step easing, about a second. The tray menu
allows a manual override.

It follows the `NightLightActive` property on
`org.gnome.SettingsDaemon.Color`, **not** the `night-light-enabled` GSetting.
The two are easy to confuse and the difference is the whole point:
`night-light-enabled` says Night Light is switched on at all, so watching it
turned the keyboard red at noon as soon as the feature was configured.
`NightLightActive` says it is in effect right now, following the schedule.

## Requirements

`python3-usb`, `python3-dbus` and `python3-gi` for the CLI and the service;
the tray additionally needs `gir1.2-gtk-3.0`,
`gir1.2-ayatanaappindicator3-0.1` and, under GNOME Shell,
`gnome-shell-extension-appindicator`. The Debian packages declare all of this.
