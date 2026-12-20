# SPDX-License-Identifier: GPL-3.0-only
# rasterize the Boost captions and scale labels
from PIL import Image

from draw import frame, font, label, split_frame, RED, SCALE

RPM_LIMITS = (6000, 7000, 8000, 9000)
NM_STEPS = {500: 100, 600: 150, 640: 160, 700: 175, 750: 150, 800: 200, 900: 150, 1000: 200}
LB_FT = 0.737562
# speed and temperature units of the backdrops after the metric one, in page/models.hpp order
LOOKS = (("MPH", "°C"), ("KM/H", "°F"), ("MPH", "°F"))


# each number sits under its own value on the bar, which starts 4 left of the image
# the full layout has room for the last number and its unit right of the bar, split screen has not
# in pound-feet the bar keeps its Nm limit and the numbers sit where their lb-ft values fall
def scale_labels(limit, rpm, bar=678, room=34, pound_feet=False):
    image = Image.new("RGBA", (bar+room, 22))
    step = 1000 if rpm else 100 if pound_feet else NM_STEPS[limit]
    if pound_feet:
        limit = limit * LB_FT
    values = range(0, int(limit)+1, step)
    face = font(15)
    tail = "×1000" if rpm else "LB-FT" if pound_feet else "NM"
    for value in values:
        text = str(value // 1000 if rpm else value)
        width = face.getlength(text) + len(text) - 1
        last = value == values[-1]
        end = bar + room - width - (3 + font(12).getlength(tail) if last else 0)
        x = min(max(0, value * bar / limit - 4 - width / 2), end)
        label(image, text, x, 16, 15, 1, RED if rpm and last else SCALE)
    label(image, tail, x + width + 3, 16, 12, 0, RED if rpm else SCALE)
    return image


# the temperature bars (layout.py) are 257 wide from x 763 and run from 40 to 160 °C (page/models.hpp)
TEMP_LEFT, TEMP_WIDTH, TEMP_LOW, TEMP_SPAN = 763, 257, 40, 120


# each number sits under its own temperature on the bar, the ends kept inside it
def temperature_labels(image, values, baseline, unit):
    face = font(14)
    for value in values:
        text = str(round(value * 1.8 + 32) if unit == "°F" else value)
        width = face.getlength(text)
        x = TEMP_LEFT + (value - TEMP_LOW) * TEMP_WIDTH / TEMP_SPAN - width / 2
        x = min(max(x, TEMP_LEFT), TEMP_LEFT + TEMP_WIDTH - width)
        label(image, text, x, baseline, 14, 0, RED if value == values[-1] else SCALE)


def split_background(speed="KM/H", temperature="°C"):
    image = split_frame()
    label(image, speed, 620, 114, 20, 2)
    for name, x, red in (("COOLANT", 18, 117), ("OIL", 405, 150)):
        label(image, name, x, 320, 18, 3)
        label(image, temperature, x+242, 320, 20)
    return image


def background(speed="KM/H", temperature="°C"):
    image = frame()
    label(image, speed, 646, 117, 20, 2)
    for name, y, red in (("COOLANT", 73, 117), ("OIL", 259, 150)):
        label(image, name, 763, y, 18, 3)
        label(image, temperature, 1005, y, 20)
        temperature_labels(image, [40, 90, red], y+52, temperature)
    return image
