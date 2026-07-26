"""Keyboard backlight control for the Lenovo Legion 5 Pro (2021, Gen 6)."""

from .controller import (
    EFFECTS,
    PAYLOAD_LENGTH,
    SECTION_COUNT,
    ColorError,
    DeviceNotFound,
    LedController,
    build_control_string,
    parse_color,
)

__version__ = "1.0.0"

__all__ = [
    "EFFECTS",
    "PAYLOAD_LENGTH",
    "SECTION_COUNT",
    "ColorError",
    "DeviceNotFound",
    "LedController",
    "build_control_string",
    "parse_color",
]
