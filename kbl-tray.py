#!/usr/bin/python3
"""
kbl-tray.py — Keyboard Backlight Night-Mode Tray Daemon
Überwacht GNOME Night Light und setzt die Tastaturfarbe mit sanftem
Fade-Übergang auf Dunkelrot (Night) bzw. schaltet sie aus (Tag).
"""

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('AyatanaAppIndicator3', '0.1')
from gi.repository import Gtk, GLib, Gio, AyatanaAppIndicator3

import dbus
import dbus.mainloop.glib
import threading
import time
import sys
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [kbl-tray] %(levelname)s: %(message)s'
)
log = logging.getLogger(__name__)

# ── Konfiguration ─────────────────────────────────────────────────────────────
COLOR_NIGHT      = (0x8b, 0x00, 0x00)   # Dunkelrot
BRIGHTNESS_NIGHT = 1
FADE_STEPS       = 24    # Anzahl Zwischenschritte
FADE_INTERVAL    = 0.04  # Sekunden zwischen Schritten (≈ 1s gesamt)

DBUS_NAME  = "org.l5p.KBLight"
DBUS_PATH  = "/org/l5p/KBLight"
DBUS_IFACE = "org.l5p.KBLight"
GSETTINGS_COLOR_SCHEMA = "org.gnome.settings-daemon.plugins.color"

# ── D-Bus Hilfsfunktionen ─────────────────────────────────────────────────────

def _dbus_set_raw(r: int, g: int, b: int, brightness: int) -> bool:
    """Setzt eine einzelne Farbe direkt (kein Logging für Fade-Steps)."""
    try:
        hex_color = f"{r:02x}{g:02x}{b:02x}"
        bus = dbus.SystemBus()
        proxy = bus.get_object(DBUS_NAME, DBUS_PATH)
        iface = dbus.Interface(proxy, DBUS_IFACE)
        params = {
            "effect":     dbus.String("static"),
            "colors":     dbus.Array([dbus.String(hex_color)] * 4, signature='s'),
            "brightness": dbus.UInt32(brightness),
            "speed":      dbus.UInt32(1),
        }
        iface.SetLight(params)
        return True
    except Exception as e:
        log.error(f"D-Bus Fehler: {e}")
        return False


def _dbus_set_off() -> bool:
    try:
        bus = dbus.SystemBus()
        proxy = bus.get_object(DBUS_NAME, DBUS_PATH)
        iface = dbus.Interface(proxy, DBUS_IFACE)
        iface.SetLight({"effect": dbus.String("off")})
        return True
    except Exception as e:
        log.error(f"D-Bus Fehler (off): {e}")
        return False


# ── Fade-Engine ───────────────────────────────────────────────────────────────

# Aktueller (geschätzter) RGB-Zustand für Fade-Startpunkt
_current_rgb: tuple[int, int, int] = (0, 0, 0)
_fade_cancel = threading.Event()
_fade_lock   = threading.Lock()


def _lerp_rgb(a: tuple, b: tuple, t: float) -> tuple[int, int, int]:
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def _fade_thread(from_rgb, to_rgb, brightness, then_off: bool, cancel: threading.Event):
    global _current_rgb
    for step in range(1, FADE_STEPS + 1):
        if cancel.is_set():
            log.debug("Fade abgebrochen")
            return
        t = step / FADE_STEPS
        # Easing: smooth-step
        t = t * t * (3 - 2 * t)
        rgb = _lerp_rgb(from_rgb, to_rgb, t)
        _dbus_set_raw(*rgb, brightness)
        _current_rgb = rgb
        time.sleep(FADE_INTERVAL)
    if then_off and not cancel.is_set():
        _dbus_set_off()
        _current_rgb = (0, 0, 0)
    log.info(f"Fade fertig → {'off' if then_off else '%02x%02x%02x' % to_rgb}")


def fade_to_color(target_rgb: tuple, brightness: int):
    """Startet einen Fade von aktuellem Zustand zur Zielfarbe."""
    global _fade_cancel
    with _fade_lock:
        _fade_cancel.set()          # laufenden Fade abbrechen
        _fade_cancel = threading.Event()
        cancel = _fade_cancel
    t = threading.Thread(
        target=_fade_thread,
        args=(_current_rgb, target_rgb, brightness, False, cancel),
        daemon=True
    )
    t.start()


def fade_to_off():
    """Faded zur Zielfarbe Schwarz, dann off."""
    global _fade_cancel
    with _fade_lock:
        _fade_cancel.set()
        _fade_cancel = threading.Event()
        cancel = _fade_cancel
    # Fade von aktueller Farbe nach (0,0,0), dann off
    t = threading.Thread(
        target=_fade_thread,
        args=(_current_rgb, (0, 0, 0), 1, True, cancel),
        daemon=True
    )
    t.start()


# ── Tray-Applikation ──────────────────────────────────────────────────────────

class KblTray:
    def __init__(self):
        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)

        self.indicator = AyatanaAppIndicator3.Indicator.new(
            "kbl-night-monitor",
            "keyboard-brightness-symbolic",
            AyatanaAppIndicator3.IndicatorCategory.HARDWARE
        )
        self.indicator.set_status(AyatanaAppIndicator3.IndicatorStatus.ACTIVE)
        self.indicator.set_menu(self._build_menu())

        self.color_settings = Gio.Settings.new(GSETTINGS_COLOR_SCHEMA)
        self.color_settings.connect("changed::night-light-enabled", self._on_night_light_changed)

        self._night_active = self.color_settings.get_boolean("night-light-enabled")
        log.info(f"Initialer Night-Light-Status: {self._night_active}")
        self._apply_color(self._night_active)


    def _build_menu(self) -> Gtk.Menu:
        menu = Gtk.Menu()

        self.status_item = Gtk.MenuItem(label="Night Light: —")
        self.status_item.set_sensitive(False)
        menu.append(self.status_item)
        menu.append(Gtk.SeparatorMenuItem())

        item_red = Gtk.MenuItem(label="→ Dunkelrot (Fade)")
        item_red.connect("activate", lambda _: fade_to_color(COLOR_NIGHT, BRIGHTNESS_NIGHT))
        menu.append(item_red)

        item_off = Gtk.MenuItem(label="→ Aus (Fade)")
        item_off.connect("activate", lambda _: fade_to_off())
        menu.append(item_off)

        menu.append(Gtk.SeparatorMenuItem())

        item_quit = Gtk.MenuItem(label="Beenden")
        item_quit.connect("activate", self._on_quit)
        menu.append(item_quit)

        menu.show_all()
        return menu

    def _on_night_light_changed(self, settings, key):
        active = settings.get_boolean(key)
        log.info(f"Night Light geändert → {active}")
        self._night_active = active
        self._apply_color(active)

    def _apply_color(self, night_active: bool):
        if night_active:
            self.status_item.set_label("Night Light: AN 🔴")
            fade_to_color(COLOR_NIGHT, BRIGHTNESS_NIGHT)
        else:
            self.status_item.set_label("Night Light: AUS ⬛")
            fade_to_off()

    def _on_quit(self, _):
        log.info("Beende kbl-tray")
        Gtk.main_quit()

    def run(self):
        log.info("kbl-tray gestartet")
        Gtk.main()


# ── Entry Point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    try:
        app = KblTray()
        app.run()
    except KeyboardInterrupt:
        sys.exit(0)
    except Exception as e:
        log.critical(f"Fataler Fehler: {e}")
        sys.exit(1)
