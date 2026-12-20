// SPDX-License-Identifier: GPL-3.0-only
// compose the instrument panel and encode it with the Sport PNG encoder
#define POWER_ENCODER
#include "apps/boost-sport/screens/power/chart.h"
#include <stdio.h>
#include <string.h>
#include <zlib.h>

static unsigned char artwork[PIXEL_BYTES], pixels[IMAGE_BYTES];
static int loaded;

static int load_art(void)
{
    uLongf bytes = sizeof artwork;
    if (!loaded)
        loaded = uncompress(artwork, &bytes, sport_power_art, ART_BYTES) == Z_OK && bytes == sizeof artwork;
    return loaded;
}

static unsigned char *at(unsigned char *frame, unsigned x, unsigned y)
{
    return frame + y * ROW_BYTES + 1 + x * 4;
}

static void tile(unsigned char *frame, int x, int y, int w, int h, unsigned offset)
{
    const unsigned char *src = artwork + offset;
    int row;
    for (row = 0; row < h; ++row, src += w * 4)
        memcpy(at(frame, x, y + row), src, w * 4);
}

void power_caption(unsigned char *frame, const char *text, int x, int y)
{
    const char glyphs[] = CHARACTERS;
    for (; *text; ++text, x += TEXT_W) {
        const char *glyph = strchr(glyphs, *text);
        if (glyph)
            tile(frame, x, y - TEXT_H / 2, TEXT_W, TEXT_H, TEXT + (glyph - glyphs) * TEXT_W * TEXT_H * 4);
    }
}

static void reading(int value, int valid, int y)
{
    unsigned magnitude = value < 0 && valid ? -value : valid ? value : 0;
    unsigned count = 0;
    int x = 957;
    if (valid) {
        do {
            unsigned glyph = magnitude % 10;
            x -= DIGIT_W;
            tile(pixels, x, y, DIGIT_W, DIGIT_H, DIGITS + glyph * DIGIT_W * DIGIT_H * 4);
            magnitude /= 10;
            ++count;
        } while (magnitude && count < 4);
    }
    if (!valid || value < 0)
        tile(pixels, x - DIGIT_W, y, DIGIT_W, DIGIT_H, DIGITS + 10 * DIGIT_W * DIGIT_H * 4);
}

static void rpm_bar(const PowerState *s)
{
    unsigned fill = s->valid & SPORT_RPM ? s->rpm : 0;
    const unsigned char *off = artwork + BARS, *on = off + BAR_W * BAR_H * 4;
    unsigned y;
    for (y = 0; y < BAR_H; ++y) {
        unsigned edge = fill >= s->rpm_limit ? BAR_W : fill * (BAR_W - BAR_TILT) / s->rpm_limit;
        unsigned char *dst = at(pixels, BAR_X, BAR_Y + y);
        if (fill && fill < s->rpm_limit)
            edge += BAR_TILT * (BAR_H - 1 - y) / (BAR_H - 1);
        memcpy(dst, on, edge * 4);
        memcpy(dst + edge * 4, off + edge * 4, (BAR_W - edge) * 4);
        off += BAR_W * 4;
        on += BAR_W * 4;
    }
}

static void peak_caption(PowerPoint peak, const char *unit, int y)
{
    char text[20];
    if (peak.rpm) {
        tile(pixels, 813, y - 9, 35, 18, PEAK_LABEL);
        snprintf(text, sizeof text, "%d %s @ %u", peak.value, unit, (unsigned)peak.rpm);
        power_caption(pixels, text, 858, y);
    }
}

#include "platform/picture/encode/encode.h"

int power_png(const PowerState *s, unsigned char *png, unsigned capacity)
{
    const PowerCurve *curve;
    unsigned status;
    if (!s || !png || capacity <= 57 || !s->rpm_limit || !load_art())
        return 0;
    curve = s->active ? &s->live : &s->last;
    status = s->active ? 1 : s->complete ? 2 : 0;
    memcpy(pixels, artwork, sizeof pixels);
    power_chart(pixels, s, curve);
    if (!status)
        tile(pixels, (LEFT + RIGHT - 320) / 2, 149, 320, 26, HINT);
    if (s->complete && (s->active || memcmp(&s->last, &s->best, sizeof s->last)))
        tile(pixels, 297, 336, 43, 22, BEST_LABEL);
    reading(s->rpm, s->valid & SPORT_RPM, 33);
    reading(s->nm, s->valid & SPORT_NM, 171);
    reading(s->ps, s->live_ps, 270);
    rpm_bar(s);
    peak_caption(power_peak(curve->nm), "Nm", 224);
    peak_caption(power_peak(curve->ps), "PS", 321);
    tile(pixels, 815, 340, 191, 24, STATUS + status * 191 * 24 * 4);
    return encode_image(png, capacity);
}
