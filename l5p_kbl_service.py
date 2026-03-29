#!/usr/bin/env python3

import dbus
import dbus.service
import dbus.mainloop.glib
from gi.repository import GLib
import usb.core
import usb.util
import re
from colorsys import hsv_to_rgb

class LedController:
    VENDOR = 0x048D
    PRODUCT = 0xC965  # Updated to match your device
    EFFECT = {"static": 1, "breath": 3, "wave": 4, "hue": 6}

    def __init__(self):
        print(f"Searching for device with vendor ID: {self.VENDOR:04x}, product ID: {self.PRODUCT:04x}")
        device = usb.core.find(idVendor=self.VENDOR, idProduct=self.PRODUCT)
        if device is None:
            print("Device not found. Listing all USB devices:")
            devices = usb.core.find(find_all=True)
            for d in devices:
                print(f"  {d.idVendor:04x}:{d.idProduct:04x} {usb.util.get_string(d, d.iProduct)}")
            raise ValueError("Light device not found")
        print(f"Device found: {usb.util.get_string(device, device.iProduct)}")
        if device.is_kernel_driver_active(0):
            print("Detaching kernel driver")
            device.detach_kernel_driver(0)
        self.device = device

    def build_control_string(
        self,
        effect,
        colors=None,
        speed=1,
        brightness=1,
        wave_direction=None,
    ):
        data = [204, 22]

        if effect == "off":
            data.append(self.EFFECT["static"])
            data += [0] * 30
            return data

        data.append(self.EFFECT[effect])
        data.append(speed)
        data.append(brightness)

        if effect not in ["static", "breath"]:
            data += [0] * 12
        else:
            chunk = None
            for section in range(0, 4):
                if section < len(colors):
                    color = colors[section].lower()

                    model = None
                    # Detect color model
                    if re.match(r"^[0-9a-f]{6}$", color):
                        # HEX model
                        chunk = [
                            int(color[i : i + 2], 16) for i in range(0, len(color), 2)
                        ]
                    else:
                        components = color.split(",")

                        if components[0].isdigit():
                            # RGB model
                            components = list(map(lambda c: int(c), components))

                            # Validate RGB input
                            for component in components:
                                if not 0 <= component <= 255:
                                    raise ValueError(
                                        f"Invalid RGB color model: {color}"
                                    )

                            chunk = list(components)

                        elif re.match(r"^\d+\.\d+$", components[0]):
                            # HSV model
                            components = list(map(lambda c: float(c), components))

                            # Validate HSV input
                            for component in components:
                                if not 0 <= component <= 1:
                                    raise ValueError(
                                        f"Invalid HSV color model: {color}"
                                    )

                            chunk = list(
                                map(lambda c: int(c * 255), hsv_to_rgb(*components))
                            )

                        else:
                            raise ValueError(f"Invalid color model: {color}")

                data += chunk

        # Unused
        data += [0]

        # Wave direction
        if wave_direction == "rtl":
            data += [1, 0]
        elif wave_direction == "ltr":
            data += [0, 1]
        else:
            data += [0, 0]

        # Unused
        data += [0] * 13

        return data

    def send_control_string(self, data):
        self.device.ctrl_transfer(
            bmRequestType=0x21,
            bRequest=0x9,
            wValue=0x03CC,
            wIndex=0x00,
            data_or_wLength=data,
        )

class KBLightService(dbus.service.Object):
    def __init__(self):
        bus_name = dbus.service.BusName('org.l5p.KBLight', bus=dbus.SystemBus())
        dbus.service.Object.__init__(self, bus_name, '/org/l5p/KBLight')
        self.controller = LedController()

    @dbus.service.method('org.l5p.KBLight', in_signature='a{sv}', out_signature='b')
    def SetLight(self, params):
        try:
            effect = params.get('effect', '')
            colors = params.get('colors', [])
            speed = params.get('speed', 1)
            brightness = params.get('brightness', 1)
            wave_direction = params.get('wave_direction')
            
            data = self.controller.build_control_string(
                effect=effect,
                colors=colors if colors else None,
                speed=speed,
                brightness=brightness,
                wave_direction=wave_direction
            )
            self.controller.send_control_string(data)
            return True
        except Exception as e:
            print(f"Error: {str(e)}")
            return False

if __name__ == '__main__':
    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    try:
        service = KBLightService()
        loop = GLib.MainLoop()
        print("KBLight Service Running...")
        loop.run()
    except Exception as e:
        print(f"Error starting service: {str(e)}")
