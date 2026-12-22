// SPDX-License-Identifier: GPL-3.0-only
// bounded ASCII record fields
#ifndef APPS_FAULT_CODES_PAGE_RECORD_FIELDS_HPP
#define APPS_FAULT_CODES_PAGE_RECORD_FIELDS_HPP

#include "apps/fault-codes/page/records.hpp"
#include <string.h>

namespace faults {
inline bool line(FILE* file, char (&buffer)[256]) {
    unsigned used = 0;
    for (int c; (c = getc(file)) != EOF; ) {
        if (c == '\n') {
            buffer[used] = 0;
            return true;
        }
        if (c < 32 || c > 126 || used == sizeof buffer - 1) return false;
        buffer[used++] = char(c);
    }
    return false;
}

inline const char* field(char*& rest) {
    char* value = rest;
    rest = strchr(value, ' ');
    if (rest) *rest++ = 0;
    else rest = value + strlen(value);
    return value;
}

inline int hexDigit(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

inline bool hex(const char* text, unsigned length) {
    if (strlen(text) != length) return false;
    for (; *text; ++text) if (hexDigit(*text) < 0) return false;
    return length != 0;
}

inline bool decimal(const char* text, uint64_t& value) {
    if (!*text) return false;
    value = 0;
    for (; *text; ++text) {
        if (*text < '0' || *text > '9') return false;
        const unsigned digit = *text - '0';
        if (value > (~uint64_t(0) - digit) / 10) return false;
        value = value * 10 + digit;
    }
    return true;
}

inline bool same(const char* left, const char* right) {
    return strcmp(left, right) == 0;
}

// two hex digits 00..EF, else -1
inline int parseAddress(const char* code) {
    if (!hex(code, 2)) return -1;
    const int value = 16 * hexDigit(code[0]) + hexDigit(code[1]);
    return value < 0xF0 ? value : -1;
}

inline bool opField(char*& rest, uint64_t expected) {
    uint64_t id;
    return same(field(rest), "op") && decimal(field(rest), id) && id == expected;
}

inline bool refusal(const char* text) {
    return strncmp(text, "refused-", 8) == 0 && hex(text + 8, 2);
}

inline bool singleWord(const char* text, size_t capacity) {
    return *text && strlen(text) < capacity && !strchr(text, ' ');
}
}
#endif
