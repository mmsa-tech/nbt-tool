// SPDX-License-Identifier: GPL-3.0-only
// what CDS tells, and the page's status rows
#ifndef APPS_CLUSTER_TEMPERATURES_PAGE_TEXT_HPP
#define APPS_CLUSTER_TEMPERATURES_PAGE_TEXT_HPP
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace dials_page {
enum { no_value = -1000 };

// the whole number after "name": in one of CDS's short JSON messages
inline int number(const char* json, const char* name) {
    char key[32];
    snprintf(key, sizeof key, "\"%s\":", name);
    const char* at = strstr(json, key);
    if (!at) return no_value;
    at += strlen(key);
    while (*at == ' ') ++at;
    char* end;
    const long value = strtol(at, &end, 10);
    return end == at || value < -60 || value > 250 ? int(no_value) : int(value);
}

inline void degrees(char* out, unsigned size, int value) {
    if (value == no_value) snprintf(out, size, "--");
    else snprintf(out, size, "%d C", value);
}

// the row takes about 26 letters; state: nbt_dials' number (dials.h), -1 when it does not run
inline const char* state_text(int state, bool on, bool test) {
    if (!on && !test) return "Switched off";
    switch (state) {
    case 1: return "Looking for the field...";
    case 2: return "No such field here";
    case 3: return test ? "Test picture is shown" : "Shown in the cluster";
    case 4: return "A route is shown";
    default: return "Starting...";
    }
}

inline void status(char* out, unsigned size, int oil, int coolant, const char* state) {
    char a[24], b[24];
    degrees(a, sizeof a, oil);
    degrees(b, sizeof b, coolant);
    snprintf(out, size, "Oil %s   Coolant %s\n%s", a, b, state);
}
}
#endif
