// SPDX-License-Identifier: GPL-3.0-only
// composite antialiased chart strokes with integer coverage
#include "apps/boost-sport/screens/power/chart.h"
#include <stdlib.h>

void power_ink(unsigned char *frame, int x, int y, PowerColor c, unsigned coverage)
{
    unsigned char *p = frame + y * ROW_BYTES + 1 + x * 4;
    unsigned front = (c.a * coverage + 127) / 255;
    unsigned back = (p[3] * (255 - front) + 127) / 255;
    unsigned a = front + back;
    if (!front)
        return;
    p[0] = (front * c.r + back * p[0] + a / 2) / a;
    p[1] = (front * c.g + back * p[1] + a / 2) / a;
    p[2] = (front * c.b + back * p[2] + a / 2) / a;
    p[3] = a;
}

static void stroke_pixel(unsigned char *frame, int x, int y, PowerColor c, unsigned coverage)
{
    if (x >= LEFT && x <= RIGHT && y >= TOP && y <= BOTTOM)
        power_ink(frame, x, y, c, coverage);
}

static void stroke(unsigned char *frame, int x, int y, int f, int steep, PowerColor c, int dashed)
{
    unsigned core = dashed ? 191 : 255;
    if (steep) {
        stroke_pixel(frame, y - 1, x, c, (255 - f) * core / 510);
        stroke_pixel(frame, y, x, c, core - f * core / 510);
        stroke_pixel(frame, y + 1, x, c, core / 2 + f * core / 510);
        stroke_pixel(frame, y + 2, x, c, f * core / 510);
    } else {
        stroke_pixel(frame, x, y - 1, c, (255 - f) * core / 510);
        stroke_pixel(frame, x, y, c, core - f * core / 510);
        stroke_pixel(frame, x, y + 1, c, core / 2 + f * core / 510);
        stroke_pixel(frame, x, y + 2, c, f * core / 510);
    }
}

static void swap(int *a, int *b)
{
    int saved = *a;
    *a = *b;
    *b = saved;
}

void power_line(unsigned char *frame, int x0, int y0, int x1, int y1, PowerColor c, int dashed)
{
    int steep = abs(y1 - y0) > abs(x1 - x0);
    int x, q8, step;
    if (steep) {
        swap(&x0, &y0);
        swap(&x1, &y1);
    }
    if (x0 > x1) {
        swap(&x0, &x1);
        swap(&y0, &y1);
    }
    q8 = y0 * 256;
    step = x0 == x1 ? 0 : (y1 - y0) * 256 / (x1 - x0);
    for (x = x0; x <= x1; ++x, q8 += step) {
        int y = q8 >= 0 ? q8 / 256 : (q8 - 255) / 256;
        if (!dashed || (x % 13 + 13) % 13 < 7)
            stroke(frame, x, y, q8 - y * 256, steep, c, dashed);
    }
}
