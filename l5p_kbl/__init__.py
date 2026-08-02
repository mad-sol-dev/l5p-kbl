"""Keyboard backlight control for the Lenovo Legion 5 Pro (2021, Gen 6)."""

from .controller import (
    EFFECTS,
    ENV_PRODUCT_ID,
    PAYLOAD_LENGTH,
    PRODUCT_IDS,
    SECTION_COUNT,
    VENDOR,
    ColorError,
    DeviceNotFound,
    LedController,
    build_control_string,
    parse_color,
    parse_product_id,
)

__version__ = "1.0.0"

__all__ = [
    "EFFECTS",
    "ENV_PRODUCT_ID",
    "PAYLOAD_LENGTH",
    "PRODUCT_IDS",
    "SECTION_COUNT",
    "VENDOR",
    "ColorError",
    "DeviceNotFound",
    "LedController",
    "build_control_string",
    "parse_color",
    "parse_product_id",
]
