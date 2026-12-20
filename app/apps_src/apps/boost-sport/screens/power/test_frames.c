// SPDX-License-Identifier: GPL-3.0-only
// render the four preview states and stress the frame capacity
#include "apps/boost-sport/screens/power/replay.h"
#include <assert.h>
#include <stdio.h>

enum { CAPACITY = 128 * 1024 };

static void save(const char *name, const unsigned char *png, int bytes)
{
    FILE *file;
    char path[80];
    snprintf(path, sizeof path, "build/boost-sport-power-%s.png", name);
    file = fopen(path, "wb");
    assert(file);
    assert(fwrite(png, 1, bytes, file) == (size_t)bytes);
    assert(fclose(file) == 0);
}

static int frame(const PowerState *s, const char *name)
{
    static unsigned char png[CAPACITY + 1];
    int bytes = power_png(s, png, CAPACITY + 1);
    assert(bytes > 57 && bytes < CAPACITY);
    assert(!power_png(s, png, bytes - 1));
    if (name) {
        assert(power_png(s, png, bytes) == bytes);
        save(name, png, bytes);
    }
    return bytes;
}

static void previews(void)
{
    PowerState s;
    power_init(&s, 8000, 600);
    power_sample(&s, 0, 840, -35, BOTH);
    printf("Ready: %d bytes\n", frame(&s, "ready"));
    power_init(&s, 8000, 600);
    play(&s, 0, MID_PULL, 0);
    printf("Recording: %d bytes\n", frame(&s, "recording"));
    play(&s, 0, FULL_PULL, 0);
    printf("Complete: %d bytes\n", frame(&s, "complete"));
    play(&s, 6000, FULL_PULL, 68);
    printf("Comparison: %d bytes\n", frame(&s, "comparison"));
}

static void zigzag(PowerState *s, uint64_t stamp, int variant, int finish)
{
    int rpm, step;
    for (rpm = 1000, step = 0; rpm <= (int)s->rpm_limit; rpm += POWER_BIN_RPM, ++step) {
        int nm = step < 3 || ((step + variant) % 4 < 2)
            ? (int)s->nm_limit * (98 - (variant % 3) * 9) / 100
            : (int)s->nm_limit * (46 + (variant % 3) * 5) / 100;
        if (variant == 4 && step % 2)
            nm = 2000;
        if (variant > 4 && step >= 3)
            nm = (int)s->nm_limit * (45 + (step * step * 29 + step * variant * 47 + variant * 71) % 80) / 100;
        power_sample(s, stamp, rpm, nm, BOTH);
        stamp += 160 + step % 4 * 19;
    }
    if (finish)
        power_sample(s, stamp, rpm, -80, BOTH);
}

static void stress(void)
{
    const unsigned limits[] = {500, 600, 640, 700, 750, 800, 900, 1000};
    unsigned rpm, i;
    int peak = 0;
    for (rpm = 6000; rpm <= 9000; rpm += 1000) {
        for (i = 0; i < sizeof limits / sizeof limits[0]; ++i) {
            int variant;
            for (variant = 1; variant <= 8; ++variant) {
                PowerState s;
                static unsigned char png[CAPACITY];
                int bytes;
                power_init(&s, rpm, limits[i]);
                zigzag(&s, 0, variant - 1, 1);
                assert(s.complete);
                zigzag(&s, 10000, variant, 0);
                assert(s.active && s.bins == 1 + (rpm - POWER_MIN_RPM) / POWER_BIN_RPM);
                bytes = frame(&s, NULL);
                if (bytes > peak) {
                    peak = power_png(&s, png, sizeof png);
                    assert(peak == bytes);
                    save("stress", png, peak);
                }
            }
        }
    }
    printf("Largest of 256 stress frames: %d bytes\n", peak);
}

int main(void)
{
    PowerState s;
    unsigned char png[60];
    power_init(&s, 8000, 600);
    assert(!power_png(NULL, png, sizeof png) && !power_png(&s, NULL, sizeof png));
    assert(!power_png(&s, png, 57));
    power_sample(&s, 0, 9999, -999, BOTH);
    assert(s.live_ps && s.ps == -1422);
    frame(&s, NULL);
    power_init(&s, 8000, 600);
    power_sample(&s, 0, 4000, -250, BOTH);
    assert(s.live_ps && s.ps == -142);
    frame(&s, "braking");
    previews();
    stress();
    return 0;
}
