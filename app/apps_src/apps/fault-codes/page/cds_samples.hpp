// SPDX-License-Identifier: GPL-3.0-only
// decoding engine and vehicle speed properties
#ifndef APPS_FAULT_CODES_PAGE_CDS_SAMPLES_HPP
#define APPS_FAULT_CODES_PAGE_CDS_SAMPLES_HPP

#include "apps/fault-codes/page/permission.hpp"
#include <ctype.h>
#include <string.h>

namespace faults {
inline bool token(const char*& text, const char* expected) {
    while (isspace(static_cast<unsigned char>(*text))) ++text;
    const size_t length = strlen(expected);
    if (strncmp(text, expected, length)) return false;
    text += length;
    return true;
}

inline Sample decodeSample(const char* text, unsigned property, uint64_t stamp) {
    const Sample missing_sample = {stamp, -1, 0};
    if (!text || !stamp || property >= 2 || !token(text, "{") ||
        !token(text, property == 0 ? "\"RPMSpeed\"" : "\"speedActual\"") ||
        !token(text, ":") || !token(text, "")) return missing_sample;
    if (*text < '0' || *text > '9' || (*text == '0' && text[1] >= '0' && text[1] <= '9')) return missing_sample;
    int value = 0;
    do {
        value = value * 10 + *text++ - '0';
        if (value > (property == 0 ? 9000 : 400)) return missing_sample;
    } while (*text >= '0' && *text <= '9');
    if (!token(text, "}") || !token(text, "") || *text) return missing_sample;
    const Sample sample = {stamp, value, value ? stamp : 0};
    return sample;
}
}
#endif
