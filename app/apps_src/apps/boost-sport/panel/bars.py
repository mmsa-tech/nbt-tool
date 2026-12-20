# SPDX-License-Identifier: GPL-3.0-only
# the Boost tracks: engine speed, torque and both temperatures
from draw import BLUE, LIGHT, RED, WHITE, track


def rpm(width=683, height=34):
    return track([WHITE]*22 + [LIGHT]*8 + [RED]*10, width, height, 8, 3, 30)


def torque(width=681, height=22):
    return track([BLUE]*15 + ["#2f8ae0"]*15, width, height, 6, 3)


def temperatures():
    for color in (BLUE, LIGHT, RED):
        yield from track([color]*32, 257, 14, 0, 2)
