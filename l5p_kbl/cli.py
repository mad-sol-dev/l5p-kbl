"""Command line front end — talks to the device directly, without the service."""

import argparse
import logging
import sys

from .controller import (
    ENV_PRODUCT_ID,
    PRODUCT_IDS,
    LedController,
    build_control_string,
    parse_product_id,
)

log = logging.getLogger(__name__)


def _product_id(text):
    """argparse type wrapper — ArgumentTypeError keeps our own wording."""
    try:
        return parse_product_id(text)
    except ValueError as err:
        raise argparse.ArgumentTypeError(str(err)) from None


def build_parser():
    argparser = argparse.ArgumentParser(
        prog="l5p-kbl",
        description="Lenovo Legion 5 Pro (2021, Gen 6) keyboard light controller",
        epilog=(
            "Colors may be given as 'rrggbb' hex, as three RGB integers "
            "(255,0,0) or as three HSV floats (0,1.0,1.0). Fewer than four "
            "colors repeat the last one across the remaining sections."
        ),
    )

    # Device selection. Added both to the top level and to every effect, so
    # that it works before *and* after the effect name; the copies suppress
    # their default so an absent flag does not overwrite the outer value.
    def add_product_id(parser, default):
        parser.add_argument(
            "--product-id",
            type=_product_id,
            action="append",
            dest="product_ids",
            default=default,
            metavar="ID",
            help=(
                "USB product id to try, e.g. 0xc995. May be repeated. "
                "Overrides the built-in list (%s). Can also be set as %s."
                % (", ".join(f"0x{p:04x}" for p in PRODUCT_IDS), ENV_PRODUCT_ID)
            ),
        )

    add_product_id(argparser, None)

    effect_subparsers = argparser.add_subparsers(help="Light effect", dest="effect")

    device_parser = argparse.ArgumentParser(add_help=False)
    add_product_id(device_parser, argparse.SUPPRESS)

    # Global options
    global_parser = argparse.ArgumentParser(add_help=False)
    global_parser.add_argument(
        "--brightness",
        type=int,
        choices=range(1, 3),
        default=1,
        help="Light brightness",
    )

    # Options for custom color settings only
    custom_parser = argparse.ArgumentParser(add_help=False)
    custom_parser.add_argument(
        "colors", nargs="+", help="Colors of sections (1-4 values)"
    )

    # Options for wave effect
    wave_parser = argparse.ArgumentParser(add_help=False)
    wave_parser.add_argument(
        "direction",
        type=str,
        choices=["ltr", "rtl"],
        help="Direction of wave",
    )

    # Options for animated effects
    animated_parser = argparse.ArgumentParser(add_help=False)
    animated_parser.add_argument(
        "--speed", type=int, choices=range(1, 5), default=1, help="Animation speed"
    )

    # Effects
    effect_subparsers.add_parser(
        "static",
        help="Static color",
        parents=[device_parser, global_parser, custom_parser],
    )

    effect_subparsers.add_parser(
        "breath",
        help="Fade light in and out",
        parents=[device_parser, global_parser, custom_parser, animated_parser],
    )

    effect_subparsers.add_parser(
        "hue",
        help="Transition across hue circle",
        parents=[device_parser, global_parser, animated_parser],
    )

    effect_subparsers.add_parser(
        "wave",
        help="Rainbow wave",
        parents=[device_parser, global_parser, animated_parser, wave_parser],
    )

    effect_subparsers.add_parser(
        "off", help="Turn light off", parents=[device_parser]
    )

    return argparser


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="l5p-kbl: %(message)s")

    argparser = build_parser()
    args = argparser.parse_args(argv)

    if args.effect is None:
        argparser.print_help(sys.stderr)
        return 2

    try:
        data = build_control_string(
            effect=args.effect,
            colors=getattr(args, "colors", None),
            speed=getattr(args, "speed", 1),
            brightness=getattr(args, "brightness", 1),
            wave_direction=getattr(args, "direction", None),
        )
    except ValueError as err:
        # ColorError is a ValueError, so both bad colors and bad effect
        # parameters land here as a usage error rather than a traceback.
        argparser.error(str(err))

    controller = LedController(product_ids=getattr(args, "product_ids", None))
    return 0 if controller.send_control_string(data) else 1


if __name__ == "__main__":
    sys.exit(main())
