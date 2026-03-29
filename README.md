# l5p-kbl — Lenovo Legion 5 Pro Keyboard Backlight Control

Python-basierte Tastaturbeleuchtungssteuerung für den Lenovo Legion 5 Pro (2024, Gen 9)
via USB-HID und D-Bus System Service.

## Komponenten

| Datei | Beschreibung |
|---|---|
| `l5p_kbl_service.py` | D-Bus System Service (`org.l5p.KBLight`) — läuft als root |
| `l5p_kbl.py` | Direktes CLI-Tool zur Steuerung |
| `kbl_control.py` | Hilfsbibliothek / Low-Level USB-Steuerung |
| `kbl-tray.py` | GNOME Tray-Daemon mit Night-Light-Integration und Fade |
| `l5p-kbl.service` | systemd Unit für den D-Bus Service |
| `org.l5p.KBLight.conf` | D-Bus Policy |
| `99-kblight.rules` | udev-Regel für USB-Gerätezugriff |
| `kbl-night-monitor.desktop` | GNOME Autostart-Entry für den Tray-Daemon |
| `install-kbl-tray.sh` | Installationsskript |

## Installation

```bash
# D-Bus Service + udev
sudo cp l5p_kbl_service.py /usr/local/bin/
sudo cp l5p-kbl.service /etc/systemd/system/
sudo cp org.l5p.KBLight.conf /etc/dbus-1/system.d/
sudo cp 99-kblight.rules /etc/udev/rules.d/
sudo systemctl daemon-reload && sudo systemctl enable --now l5p-kbl.service

# Tray-Daemon
./install-kbl-tray.sh
```

## Tray-Daemon

`kbl-tray.py` überwacht den GNOME Night Light Status und setzt die Tastaturfarbe automatisch:

- **Night Light AN** → Fade auf Dunkelrot (`#8b0000`)
- **Night Light AUS** → Fade auf Schwarz, dann aus

Fade: 24 Schritte, Smooth-Step-Easing, ~1 Sekunde. Manuelles Override über das Tray-Menü.

## Hardware

- Vendor ID: `0x048D`, Product ID: `0xC965`
- Effekte: `static`, `breath`, `wave`, `hue`, `off`
- 4 Zonen, RGB, Brightness 1–2
