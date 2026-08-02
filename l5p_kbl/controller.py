"""Low-level control of the Lenovo Legion 5 Pro (2021, Gen 6) keyboard light.

Derived from imShara/l5p-kbl (Shara, 2021, MIT).

Payload description (33 bytes)

    HEADER ........... cc
    HEADER ........... 16
    EFFECT ........... 01 - static / 03 - breath / 04 - wave / 06 - hue
    SPEED ............ 01 / 02 / 03 / 04
    BRIGHTNESS ....... 01 / 02
    RED SECTION 1 .... 00-ff
    GREEN SECTION 1 .. 00-ff
    BLUE SECTION 1 ... 00-ff
    RED SECTION 2 .... 00-ff
    GREEN SECTION 2 .. 00-ff
    BLUE SECTION 2 ... 00-ff
    RED SECTION 3 .... 00-ff
    GREEN SECTION 3 .. 00-ff
    BLUE SECTION 3 ... 00-ff
    RED SECTION 4 .... 00-ff
    GREEN SECTION 4 .. 00-ff
    BLUE SECTION 4 ... 00-ff
    UNUSED ........... 00
    WAVE MODE RTL .... 00 / 01
    WAVE MODE LTR .... 00 / 01
    UNUSED ........... 00 (x13)
"""

import logging
import re
from colorsys import hsv_to_rgb

import usb.core
import usb.util

log = logging.getLogger(__name__)

PAYLOAD_LENGTH = 33
SECTION_COUNT = 4

# Unrelated to SECTION_COUNT: a colour has three components because it is a
# colour, not because the keyboard happens to have four sections.
COLOR_COMPONENTS = 3

EFFECTS = {"static": 1, "breath": 3, "wave": 4, "hue": 6}

# Only these two read the colour sections; the rest zero them out.
COLOR_EFFECTS = ("static", "breath")

SPEED_RANGE = (1, 4)
BRIGHTNESS_RANGE = (1, 2)
WAVE_DIRECTIONS = ("ltr", "rtl")


class ColorError(ValueError):
    """A colour argument could not be parsed."""


class DeviceNotFound(Exception):
    """The keyboard light device is not reachable."""


def parse_color(color):
    """Turn a single colour argument into an ``[r, g, b]`` triple of 0-255 ints.

    Three notations are accepted, all requiring exactly three components:

        hex  ``ff0000``
        RGB  ``255,0,0``    three integers 0-255
        HSV  ``0,1.0,1.0``  three floats 0-1

    RGB and HSV are told apart by the decimal point, and that test comes
    *first*: ``0,0.5,1.0`` starts with something ``str.isdigit`` accepts, so
    checking for an integer first used to route it into the RGB branch, where
    ``int("0.5")`` raised. HSV therefore only worked by accident, when the hue
    happened to be written with a decimal point.
    """
    color = color.strip().lower()

    if re.fullmatch(r"[0-9a-f]{6}", color):
        return [int(color[i : i + 2], 16) for i in range(0, 6, 2)]

    components = [component.strip() for component in color.split(",")]

    # A wrong component count used to shift every following section by a byte
    # and silently produce a differently-coloured keyboard.
    if len(components) != COLOR_COMPONENTS:
        raise ColorError(
            f"invalid color {color!r}: expected 'rrggbb', three RGB integers "
            f"(0-255) or three HSV floats (0-1), got {len(components)} "
            f"comma-separated component(s)"
        )

    if any("." in component for component in components):
        return _parse_hsv(color, components)
    return _parse_rgb(color, components)


def _parse_hsv(color, components):
    try:
        values = [float(component) for component in components]
    except ValueError:
        raise ColorError(
            f"invalid HSV color {color!r}: expected three floats 0-1, "
            f"e.g. '0,1.0,1.0'"
        ) from None

    for value in values:
        if not 0 <= value <= 1:
            raise ColorError(
                f"invalid HSV color {color!r}: component {value} outside 0-1"
            )

    return [int(value * 255) for value in hsv_to_rgb(*values)]


def _parse_rgb(color, components):
    try:
        values = [int(component) for component in components]
    except ValueError:
        raise ColorError(
            f"invalid RGB color {color!r}: expected three integers 0-255, "
            f"e.g. '255,0,0'"
        ) from None

    for value in values:
        if not 0 <= value <= 255:
            raise ColorError(
                f"invalid RGB color {color!r}: component {value} outside 0-255"
            )

    return values


def build_control_string(
    effect,
    colors=None,
    speed=1,
    brightness=1,
    wave_direction=None,
):
    """Build the 33-byte control payload for one light setting.

    Everything is validated before the first byte is emitted. The old version
    built as it went, so ``colors=None`` with ``effect="static"`` reached
    ``data += None`` and raised ``TypeError`` — over D-Bus that call is
    reachable and surfaced as a bare ``False``.
    """
    if effect != "off" and effect not in EFFECTS:
        known = ", ".join(["off", *sorted(EFFECTS)])
        raise ValueError(f"unknown effect {effect!r}: expected one of {known}")

    data = [204, 22]

    if effect == "off":
        data.append(EFFECTS["static"])
        data += [0] * 30
        return data

    _check_range("speed", speed, SPEED_RANGE)
    _check_range("brightness", brightness, BRIGHTNESS_RANGE)

    if wave_direction is not None and wave_direction not in WAVE_DIRECTIONS:
        expected = " or ".join(WAVE_DIRECTIONS)
        raise ValueError(
            f"unknown wave direction {wave_direction!r}: expected {expected}"
        )

    data.append(EFFECTS[effect])
    data.append(speed)
    data.append(brightness)

    if effect not in COLOR_EFFECTS:
        data += [0] * 12
    else:
        if not colors:
            raise ValueError(f"effect {effect!r} needs at least one color")
        if len(colors) > SECTION_COUNT:
            raise ValueError(
                f"effect {effect!r} takes at most {SECTION_COUNT} colors "
                f"(one per section), got {len(colors)}"
            )

        chunks = [parse_color(color) for color in colors]
        # Fewer than four colours is intentional and means "one colour for all":
        # the last one is repeated across the remaining sections.
        chunks += [chunks[-1]] * (SECTION_COUNT - len(chunks))
        for chunk in chunks:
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


def _check_range(name, value, bounds):
    low, high = bounds
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{name} must be an integer {low}-{high}, got {value!r}")
    if not low <= value <= high:
        raise ValueError(f"{name} must be {low}-{high}, got {value}")


class LedController:
    """Sends control payloads to the keyboard light over USB.

    The device handle is acquired lazily and can be re-acquired at any time.
    Looking the device up once in the constructor meant that after a
    suspend/resume cycle or a USB reset the handle was dead and *every*
    subsequent transfer failed until the service was restarted — and that the
    service could not even start while the device was absent.
    """

    # Integrated Technology Express, Inc. ITE Device(8295)
    VENDOR = 0x048D
    PRODUCT = 0xC965

    def __init__(self):
        self.device = None

    def release_device(self):
        """Drop the current handle, freeing the underlying libusb resources.

        Without this the retry path leaks one handle per failed transfer, which
        adds up in a daemon that runs for weeks and fails occasionally.
        """
        if self.device is None:
            return
        try:
            usb.util.dispose_resources(self.device)
        except usb.core.USBError as err:
            # The device is already gone — nothing left to free.
            log.debug("Releasing the device handle failed: %s", err)
        finally:
            self.device = None

    def find_device(self):
        """(Re-)acquire the USB handle, replacing any previous one."""
        self.release_device()

        device = usb.core.find(idVendor=self.VENDOR, idProduct=self.PRODUCT)
        if device is None:
            raise DeviceNotFound(
                f"light device {self.VENDOR:04x}:{self.PRODUCT:04x} not found"
            )

        # Prevent usb.core.USBError: [Errno 16] Resource busy
        if device.is_kernel_driver_active(0):
            device.detach_kernel_driver(0)

        self.device = device
        return device

    def send_control_string(self, data):
        """Send a payload, retrying once with a freshly acquired handle.

        Returns True on success and False on failure rather than raising, so a
        missing or re-enumerated device is reported per call instead of taking
        the caller down.
        """
        for attempt in (1, 2):
            try:
                if self.device is None:
                    self.find_device()
                self.device.ctrl_transfer(
                    bmRequestType=0x21,
                    bRequest=0x9,
                    wValue=0x03CC,
                    wIndex=0x00,
                    data_or_wLength=data,
                )
                return True
            except DeviceNotFound as err:
                log.error("%s", err)
                return False
            except usb.core.USBError as err:
                # Most likely a stale handle after suspend/resume or a USB
                # reset. Drop it so the next attempt looks the device up again.
                self.release_device()
                if attempt == 1:
                    log.warning("USB transfer failed (%s), re-acquiring device", err)
                    continue
                log.error("USB transfer failed after re-acquiring device: %s", err)
                return False

        return False
