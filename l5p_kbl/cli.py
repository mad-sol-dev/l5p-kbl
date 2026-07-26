"""Command line front end — talks to the device directly, without the service."""

import argparse
import logging
import sys

from .controller import LedController, build_control_string

log = logging.getLogger(__name__)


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

    effect_subparsers = argparser.add_subparsers(help="Light effect", dest="effect")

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
        "static", help="Static color", parents=[global_parser, custom_parser]
    )

    effect_subparsers.add_parser(
        "breath",
        help="Fade light in and out",
        parents=[global_parser, custom_parser, animated_parser],
    )

    effect_subparsers.add_parser(
        "hue",
        help="Transition across hue circle",
        parents=[global_parser, animated_parser],
    )

    effect_subparsers.add_parser(
        "wave",
        help="Rainbow wave",
        parents=[global_parser, animated_parser, wave_parser],
    )

    effect_subparsers.add_parser("off", help="Turn light off")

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

    return 0 if LedController().send_control_string(data) else 1


if __name__ == "__main__":
    sys.exit(main())
