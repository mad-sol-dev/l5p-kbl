# l5p-kbl — Lenovo Legion 5 Pro Keyboard Backlight Control

Python-basierte Tastaturbeleuchtungssteuerung für den Lenovo Legion 5 Pro
(2021, Gen 6, Ryzen 7 5800H) via USB-HID und D-Bus System Service.

Fork von [imShara/l5p-kbl](https://github.com/imShara/l5p-kbl) (Shara, 2021,
MIT). Von dort stammen das Payload-Format und der ursprüngliche Controller-Code;
D-Bus-Dienst, Tray-Daemon und Paketierung kamen hier dazu. Siehe [LICENSE](LICENSE).

## Komponenten

| Datei | Beschreibung |
|---|---|
| `l5p_kbl/controller.py` | Gemeinsamer Kern: Farbparser, Payload-Bau, USB-Transfer |
| `l5p_kbl/cli.py` | CLI (`l5p-kbl`) — spricht direkt mit dem Gerät |
| `l5p_kbl/service.py` | D-Bus System Service `org.l5p.KBLight` (`l5p-kbl-service`), läuft als root |
| `kbl_control.py` | D-Bus-Client zum Ansteuern des Dienstes |
| `kbl-tray.py` | GNOME Tray-Daemon mit Night-Light-Integration und Fade |
| `l5p-kbl.service` | systemd Unit für den D-Bus Service |
| `org.l5p.KBLight.conf` | D-Bus Policy |
| `99-kblight.rules` | udev-Regel für USB-Gerätezugriff |
| `kbl-night-monitor.desktop` | GNOME Autostart-Entry für den Tray-Daemon |
| `install-kbl-tray.sh` | Installationsskript (entfällt mit dem Debian-Paket) |

## CLI

```bash
l5p-kbl static ff0000              # eine Farbe für alle vier Sektionen
l5p-kbl static ff0000 00ff00       # Sektion 1 rot, 2-4 grün
l5p-kbl breath 00ff00 --speed 3
l5p-kbl wave ltr --speed 2
l5p-kbl hue --speed 4
l5p-kbl off
```

Farben in drei Notationen, jeweils genau drei Komponenten:

| Notation | Beispiel | Wertebereich |
|---|---|---|
| Hex | `ff0000` | `00`–`ff` |
| RGB | `255,0,0` | 0–255, ganzzahlig |
| HSV | `0,1.0,1.0` | 0–1, mit Dezimalpunkt |

RGB und HSV werden am Dezimalpunkt unterschieden — `0,1,1` ist RGB
(fast schwarz), `0,1.0,1.0` ist HSV (rot).

Weniger als vier Farben heißt „letzte Farbe für die restlichen Sektionen".

## Tray-Daemon

`kbl-tray.py` folgt dem GNOME-Night-Light-*Zustand* (D-Bus-Property
`NightLightActive` auf `org.gnome.SettingsDaemon.Color`, nicht der
`night-light-enabled`-Einstellung) und setzt die Tastaturfarbe automatisch:

- **Night Light aktiv** → Fade auf Dunkelrot (`#8b0000`)
- **Night Light inaktiv** → Fade auf Schwarz, dann aus

Fade: 24 Schritte, Smooth-Step-Easing, ~1 Sekunde. Manuelles Override über das
Tray-Menü.

## Installation

```bash
# D-Bus Service + udev
sudo cp l5p-kbl.service /etc/systemd/system/
sudo cp org.l5p.KBLight.conf /etc/dbus-1/system.d/
sudo cp 99-kblight.rules /etc/udev/rules.d/
sudo systemctl daemon-reload && sudo systemctl enable --now l5p-kbl.service

# Tray-Daemon
./install-kbl-tray.sh
```

Benötigt `python3-usb`, `python3-dbus` und `python3-gi`; der Tray zusätzlich
`gir1.2-gtk-3.0` und `gir1.2-ayatanaappindicator3-0.1`.

## Hardware

- Vendor ID: `0x048D`, Product ID: `0xC965`
- Effekte: `static`, `breath`, `wave`, `hue`, `off`
- 4 Zonen, RGB, Brightness 1–2
