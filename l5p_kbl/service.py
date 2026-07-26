"""D-Bus system service exposing the keyboard light as org.l5p.KBLight."""

import logging

import dbus
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib

from .controller import LedController, build_control_string

log = logging.getLogger(__name__)

BUS_NAME = "org.l5p.KBLight"
OBJECT_PATH = "/org/l5p/KBLight"
INTERFACE = "org.l5p.KBLight"


class KBLightService(dbus.service.Object):
    def __init__(self):
        bus_name = dbus.service.BusName(BUS_NAME, bus=dbus.SystemBus())
        dbus.service.Object.__init__(self, bus_name, OBJECT_PATH)
        # No device lookup here on purpose: the service has to come up even
        # with the keyboard absent, otherwise a constructor raising plus
        # Restart=on-failure turns into a restart loop. The controller
        # acquires (and re-acquires) the handle per call.
        self.controller = LedController()

    @dbus.service.method(INTERFACE, in_signature="a{sv}", out_signature="b")
    def SetLight(self, params):
        try:
            data = build_control_string(
                effect=str(params.get("effect", "")),
                colors=[str(color) for color in params.get("colors", [])] or None,
                speed=int(params.get("speed", 1)),
                brightness=int(params.get("brightness", 1)),
                wave_direction=_optional_str(params.get("wave_direction")),
            )
        except (ValueError, TypeError) as err:
            log.error("Rejected SetLight: %s", err)
            return False

        return self.controller.send_control_string(data)


def _optional_str(value):
    return None if value is None else str(value)


def main():
    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s [l5p-kbl-service] %(message)s"
    )
    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)

    try:
        KBLightService()
    except dbus.DBusException as err:
        log.critical("Cannot claim %s on the system bus: %s", BUS_NAME, err)
        return 1

    log.info("Service running on %s", BUS_NAME)
    try:
        GLib.MainLoop().run()
    except KeyboardInterrupt:
        log.info("Shutting down")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
