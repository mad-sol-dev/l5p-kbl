#!/usr/bin/env python3

import dbus
import sys

def set_light(effect, colors, speed=1, brightness=1, wave_direction=None):
    bus = dbus.SystemBus()
    kblight_object = bus.get_object('org.l5p.KBLight', '/org/l5p/KBLight')
    kblight_interface = dbus.Interface(kblight_object, 'org.l5p.KBLight')
    
    params = {
        'effect': effect,
        'speed': dbus.UInt32(speed),
        'brightness': dbus.UInt32(brightness),
    }
    
    if colors:
        params['colors'] = colors
    
    if wave_direction:
        params['wave_direction'] = wave_direction

    success = kblight_interface.SetLight(params)
    return success

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: kbl_control.py <effect> [color1] [color2] [color3] [color4] [--speed <1-4>] [--brightness <1-2>] [--wave-direction <ltr|rtl>]")
        sys.exit(1)

    effect = sys.argv[1]
    args = sys.argv[2:]
    speed = 1
    brightness = 1
    wave_direction = None
    colors = []

    while args:
        if args[0] == '--speed':
            speed = int(args[1])
            args = args[2:]
        elif args[0] == '--brightness':
            brightness = int(args[1])
            args = args[2:]
        elif args[0] == '--wave-direction':
            wave_direction = args[1]
            args = args[2:]
        else:
            colors.append(args[0])
            args = args[1:]

    success = set_light(effect, colors, speed, brightness, wave_direction)
    if success:
        print("Keyboard light settings applied successfully.")
    else:
        print("Failed to apply keyboard light settings.")
