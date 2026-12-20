// SPDX-License-Identifier: GPL-3.0-only
// the sixteen N20 readings of the page, how each is shown and which cylinder stands out
#ifndef APPS_ENGINE_N20_PAGE_ENGINE_HPP
#define APPS_ENGINE_N20_PAGE_ENGINE_HPP
#include <stdint.h>
#include <stdio.h>

namespace engine {
// the order of reader/files.cpp and of the channels an install writes
enum Channel {
    misfire_1, misfire_2, misfire_3, misfire_4,
    ignition_1, ignition_2, ignition_3, ignition_4,
    vanos_intake, vanos_intake_target, vanos_exhaust, vanos_exhaust_target,
    valve_lift, valve_lift_target, mixture, lambda_controller,
    channel_count
};
// the labels of the page: one per reading, then the status line
enum { status_text = channel_count, text_count };
enum Mark { mark_none, mark_amber, mark_red };
// a reading older than this shows as missing; the misfire counters change slowly and are asked less often
enum { stale_ms = 5000, counter_stale_ms = 20000, counter_every_ms = 5000 };
// an ignition angle this many tenths of a degree under the mean of the other cylinders marks its cylinder
enum { retard_tenths = 30 };

struct Reading {
    double value;
    uint64_t ms;
    bool refused;
};

struct State {
    Reading readings[channel_count];
};

inline bool counter(unsigned i) { return i <= misfire_4; }

inline bool fresh(const State& s, unsigned i, uint64_t now) {
    const Reading& r = s.readings[i];
    return r.ms && !r.refused && now >= r.ms && now - r.ms <= uint64_t(counter(i) ? counter_stale_ms : stale_ms);
}

inline void accept(State& s, unsigned i, double value, uint64_t ms) {
    if (i >= unsigned(channel_count) || !ms) return;
    s.readings[i].value = value;
    s.readings[i].ms = ms;
    s.readings[i].refused = false;
}

inline void refuse(State& s, unsigned i) {
    if (i < unsigned(channel_count)) s.readings[i].refused = true;
}

// the channels to ask now: everything the car gives, the counters only every few seconds
inline unsigned wanted(const State& s, uint64_t now) {
    unsigned mask = 0;
    for (unsigned i = 0; i < unsigned(channel_count); ++i) {
        const Reading& r = s.readings[i];
        if (r.refused) continue;
        if (counter(i) && r.ms && now >= r.ms && now - r.ms < uint64_t(counter_every_ms)) continue;
        mask |= 1u << i;
    }
    return mask;
}

// what a cylinder (0..3) shows: red when it alone has the most misfires, amber when its ignition is retarded
inline Mark mark(const State& s, unsigned cylinder, uint64_t now) {
    if (cylinder > 3) return mark_none;
    const unsigned own = misfire_1 + cylinder;
    if (fresh(s, own, now) && s.readings[own].value >= 1) {
        bool most = true;
        for (unsigned c = 0; c < 4; ++c)
            if (c != cylinder && fresh(s, misfire_1 + c, now) && s.readings[misfire_1 + c].value >= s.readings[own].value)
                most = false;
        if (most) return mark_red;
    }
    const unsigned angle = ignition_1 + cylinder;
    if (!fresh(s, angle, now)) return mark_none;
    double sum = 0;
    unsigned others = 0;
    for (unsigned c = 0; c < 4; ++c) {
        if (c == cylinder || !fresh(s, ignition_1 + c, now)) continue;
        sum += s.readings[ignition_1 + c].value;
        ++others;
    }
    if (others < 2) return mark_none;
    return (sum / others - s.readings[angle].value) * 10 >= retard_tenths ? mark_amber : mark_none;
}

inline long rounded(double value) {
    return long(value < 0 ? value - 0.5 : value + 0.5);
}

// tenths or hundredths without printf's floating point, which the page library keeps out
inline void fixed(char* out, unsigned capacity, double value, unsigned places, bool sign) {
    const long scale = places == 2 ? 100 : places == 1 ? 10 : 1;
    const long n = rounded(value * scale);
    const unsigned long a = n < 0 ? -n : n;
    const char* prefix = n < 0 ? "-" : sign && n > 0 ? "+" : "";
    if (!places) snprintf(out, capacity, "%s%lu", prefix, a);
    else snprintf(out, capacity, places == 2 ? "%s%lu.%02lu" : "%s%lu.%lu", prefix, a / scale, a % scale);
}

inline void text(const State& s, unsigned i, uint64_t now, char* out, unsigned capacity) {
    if (!capacity) return;
    *out = 0;
    if (i == unsigned(status_text)) {
        for (unsigned c = 0; c < 4; ++c)
            if (mark(s, c, now) == mark_red) {
                snprintf(out, capacity, "Misfires: cylinder %u", c + 1);
                return;
            }
        for (unsigned c = 0; c < 4; ++c)
            if (mark(s, c, now) == mark_amber) {
                snprintf(out, capacity, "Ignition retarded: cylinder %u", c + 1);
                return;
            }
        unsigned counted = 0;
        for (unsigned c = 0; c < 4; ++c) counted += fresh(s, misfire_1 + c, now);
        if (counted == 4) snprintf(out, capacity, "No cylinder stands out");
        return;
    }
    if (i >= unsigned(channel_count)) return;
    const Reading& r = s.readings[i];
    if (r.refused) {
        snprintf(out, capacity, "n/a");
        return;
    }
    if (!fresh(s, i, now)) {
        snprintf(out, capacity, "--");
        return;
    }
    if (counter(i)) fixed(out, capacity, r.value, 0, false);
    else if (i == valve_lift || i == valve_lift_target) fixed(out, capacity, r.value, 2, false);
    // the two mixture factors as a correction in percent
    else if (i == mixture || i == lambda_controller) fixed(out, capacity, (r.value - 1) * 100, 1, true);
    else fixed(out, capacity, r.value, 1, false);
}
}
#endif
