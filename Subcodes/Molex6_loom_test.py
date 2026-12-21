"""
6-pin Molex loom continuity test.

Checks which pins of the 6-pin Molex connector are connected to each other.
Pins 2, 4 and 6 are all GND. Pins 2 and 4 MUST be joined (test fails if
not). Pin 6 is GND but not connected to anything else in this loom. Any
connection other than 2-4 is a short.

    Pin  Colour   Function
    1    Yellow   signal
    2    Black    GND
    3    Orange   signal
    4    Black    GND
    5    Red      signal
    6    Black    GND

The Pi pins are PIN_1..PIN_6 from Arm_loom_test (same adapter), so changing
them there changes them here too.

Method: every pin is an input with pull-down. Each pin in turn is driven HIGH
and the others are read; any that read HIGH are connected to it. A reading in
either direction counts as a connection.
"""

import time
import lgpio

try:
    from Subcodes.Arm_loom_test import PIN_1, PIN_2, PIN_3, PIN_4, PIN_5, PIN_6
except ImportError:     # run directly: python3 Subcodes/Molex6_loom_test.py
    from Arm_loom_test import PIN_1, PIN_2, PIN_3, PIN_4, PIN_5, PIN_6

GPIO_CHIP = 4
SETTLE_S = 0.01

# Connector pin number -> Pi GPIO
PINS = {1: PIN_1, 2: PIN_2, 3: PIN_3, 4: PIN_4, 5: PIN_5, 6: PIN_6}

COLOURS = {1: "Yellow", 2: "Black", 3: "Orange", 4: "Black", 5: "Red", 6: "Black"}

GND_PINS = (2, 4, 6)

# The only pair that must be connected. Pin 6 is GND but stands alone, so a
# connection from 6 to anything (2 and 4 included) is a short.
EXPECTED_PAIRS = {frozenset((2, 4))}


def pin_name(p):
    return f"Pin {p} ({COLOURS[p]})"


def scan():
    """
    Raw scan. Returns a set of frozenset({a, b}) for every pair of connector
    pins that are connected.
    """
    h = lgpio.gpiochip_open(GPIO_CHIP)
    connected = set()
    try:
        for gpio in PINS.values():
            try:
                lgpio.gpio_free(h, gpio)
            except Exception:
                pass
            lgpio.gpio_claim_input(h, gpio, lgpio.SET_PULL_DOWN)

        for a, gpio_a in PINS.items():
            lgpio.gpio_free(h, gpio_a)
            lgpio.gpio_claim_output(h, gpio_a, 1)
            time.sleep(SETTLE_S)

            for b, gpio_b in PINS.items():
                if b != a and lgpio.gpio_read(h, gpio_b) == 1:
                    connected.add(frozenset((a, b)))

            # Drive low before letting go, so the line is not left charged
            # for the next pin's reading.
            lgpio.gpio_write(h, gpio_a, 0)
            lgpio.gpio_free(h, gpio_a)
            lgpio.gpio_claim_input(h, gpio_a, lgpio.SET_PULL_DOWN)
    finally:
        for gpio in PINS.values():
            try:
                lgpio.gpio_free(h, gpio)
            except Exception:
                pass
        lgpio.gpiochip_close(h)
    return connected


def molex6_loom():
    """
    Run the test. Returns a dict:
        connections  {pin: [pins it is connected to]} for all 6 pins
        shorts       sorted list of (a, b) pairs that should NOT be connected
        gnd_open     sorted list of expected pairs (2-4) that are NOT connected
        passed       True when there are no shorts and 2-4 is connected
    """
    connected = scan()

    connections = {p: [] for p in PINS}
    for pair in connected:
        a, b = sorted(pair)
        connections[a].append(b)
        connections[b].append(a)
    for p in connections:
        connections[p].sort()

    shorts = sorted(tuple(sorted(p)) for p in connected - EXPECTED_PAIRS)
    gnd_open = sorted(tuple(sorted(p)) for p in EXPECTED_PAIRS - connected)

    return {
        "connections": connections,
        "shorts": shorts,
        "gnd_open": gnd_open,
        "passed": not shorts and not gnd_open,
    }


if __name__ == "__main__":
    r = molex6_loom()
    for p, others in r["connections"].items():
        print(f"{pin_name(p):18} -> {', '.join(map(str, others)) or '-'}")
    for a, b in r["shorts"]:
        print(f"SHORT: {pin_name(a)} <-> {pin_name(b)}")
    for a, b in r["gnd_open"]:
        print(f"GND OPEN: {pin_name(a)} <-> {pin_name(b)}")
    print("PASS" if r["passed"] else "FAIL")
