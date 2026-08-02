#!/usr/bin/python3
"""
kbl-tray.py — Keyboard Backlight Night-Mode Tray Daemon

Überwacht, ob GNOME Night Light *gerade aktiv ist*, und setzt die
Tastaturfarbe mit sanftem Fade-Übergang auf Dunkelrot (Night) bzw. schaltet
sie aus (Tag).
"""

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('AyatanaAppIndicator3', '0.1')
from gi.repository import Gtk, AyatanaAppIndicator3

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

# Night Light: der *Zustand*, nicht die Einstellung. `night-light-enabled` aus
# GSettings sagt nur, dass Night Light eingeschaltet ist — die Tastatur wurde
# damit auch mittags rot. Diese Property folgt dem Zeitplan.
COLOR_NAME  = "org.gnome.SettingsDaemon.Color"
COLOR_PATH  = "/org/gnome/SettingsDaemon/Color"
COLOR_IFACE = "org.gnome.SettingsDaemon.Color"
NIGHT_LIGHT_PROPERTY = "NightLightActive"


# ── D-Bus Client für den Systemdienst ─────────────────────────────────────────

class KBLightClient:
    """Hält Proxy und Interface fest, statt sie pro Fade-Schritt neu zu bauen.

    Ein Fade sind 24 Aufrufe; vorher entstanden dabei 24 Proxys und 24
    Interfaces. Bei einem D-Bus-Fehler — typischerweise ein Neustart des
    Systemdienstes — wird der Cache verworfen und der Aufruf einmal
    wiederholt; das ist der Reconnect-Pfad.
    """

    def __init__(self):
        self._iface = None
        self._lock = threading.Lock()

    def _get_iface(self):
        with self._lock:
            if self._iface is None:
                bus = dbus.SystemBus()
                proxy = bus.get_object(DBUS_NAME, DBUS_PATH)
                self._iface = dbus.Interface(proxy, DBUS_IFACE)
            return self._iface

    def _invalidate(self):
        with self._lock:
            self._iface = None

    def _call(self, params, what):
        for attempt in (1, 2):
            try:
                self._get_iface().SetLight(params)
                return True
            except dbus.DBusException as e:
                self._invalidate()
                if attempt == 1:
                    log.debug(f"D-Bus Aufruf fehlgeschlagen ({e}), neu verbinden")
                    continue
                log.error(f"D-Bus Fehler ({what}): {e}")
                return False
        return False

    def set_color(self, r: int, g: int, b: int, brightness: int) -> bool:
        hex_color = f"{r:02x}{g:02x}{b:02x}"
        params = {
            "effect":     dbus.String("static"),
            "colors":     dbus.Array([dbus.String(hex_color)] * 4, signature='s'),
            "brightness": dbus.UInt32(brightness),
            "speed":      dbus.UInt32(1),
        }
        return self._call(params, f"static {hex_color}")

    def set_off(self) -> bool:
        return self._call({"effect": dbus.String("off")}, "off")


client = KBLightClient()


# ── Fade-Engine ───────────────────────────────────────────────────────────────

# Aktueller RGB-Zustand als Fade-Startpunkt. Das ist eine Schätzung: sie
# stimmt nur, solange niemand sonst die Beleuchtung setzt. Ein `l5p-kbl static
# …` von Hand oder ein zweiter Client entwertet den Wert, der nächste Fade
# startet dann von der falschen Farbe. Der Dienst gibt seinen Zustand nicht
# zurück, also bleibt es dabei.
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
        client.set_color(*rgb, brightness)
        _current_rgb = rgb
        time.sleep(FADE_INTERVAL)
    if then_off and not cancel.is_set():
        client.set_off()
        _current_rgb = (0, 0, 0)
    log.info(f"Fade fertig → {'off' if then_off else '%02x%02x%02x' % to_rgb}")


def _start_fade(to_rgb, brightness, then_off):
    global _fade_cancel
    with _fade_lock:
        _fade_cancel.set()          # laufenden Fade abbrechen
        _fade_cancel = threading.Event()
        cancel = _fade_cancel
    t = threading.Thread(
        target=_fade_thread,
        args=(_current_rgb, to_rgb, brightness, then_off, cancel),
        daemon=True
    )
    t.start()


def fade_to_color(target_rgb: tuple, brightness: int):
    """Startet einen Fade von aktuellem Zustand zur Zielfarbe."""
    _start_fade(target_rgb, brightness, False)


def fade_to_off():
    """Faded zur Zielfarbe Schwarz, dann off."""
    _start_fade((0, 0, 0), 1, True)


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

        self._session_bus = dbus.SessionBus()
        self._session_bus.add_signal_receiver(
            self._on_properties_changed,
            dbus_interface=dbus.PROPERTIES_IFACE,
            signal_name="PropertiesChanged",
            bus_name=COLOR_NAME,
            path=COLOR_PATH,
        )

        self._night_active = self._read_night_light_active()
        log.info(f"Initialer Night-Light-Zustand: {self._night_active}")
        self._apply_color(self._night_active)

    def _read_night_light_active(self) -> bool:
        try:
            proxy = self._session_bus.get_object(COLOR_NAME, COLOR_PATH)
            props = dbus.Interface(proxy, dbus.PROPERTIES_IFACE)
            return bool(props.Get(COLOR_IFACE, NIGHT_LIGHT_PROPERTY))
        except dbus.DBusException as e:
            # gnome-settings-daemon noch nicht da (Autostart-Rennen) — als
            # "aus" behandeln, das PropertiesChanged-Signal korrigiert das.
            log.warning(f"{NIGHT_LIGHT_PROPERTY} nicht lesbar: {e}")
            return False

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

    def _on_properties_changed(self, interface_name, changed, invalidated):
        if str(interface_name) != COLOR_IFACE:
            return

        if NIGHT_LIGHT_PROPERTY in changed:
            active = bool(changed[NIGHT_LIGHT_PROPERTY])
        elif NIGHT_LIGHT_PROPERTY in [str(name) for name in invalidated]:
            # Properties declared EmitsChangedSignal=invalidates carry no value
            # in the signal — only the name shows up here and the value has to
            # be read back. Ignoring this list means the signal fires and the
            # tray sits still.
            active = self._read_night_light_active()
        else:
            return

        if active == self._night_active:
            return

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
