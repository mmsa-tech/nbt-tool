// SPDX-License-Identifier: GPL-3.0-only
// the channels file an install writes next to a Sport page, read by its reader and its page
#ifndef PLATFORM_SPORT_CHANNELS_SPORT_CHANNELS_HPP
#define PLATFORM_SPORT_CHANNELS_SPORT_CHANNELS_HPP

#include "platform/sport-reader/sport-reader.h"
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

namespace sport {

// one line per channel of the app's table: "<ecu> <did> <bytes> <mul> <div> <add> <signed>", ecu and did
// in hex, or "-" for a value the car lacks
struct ChannelScale {
    unsigned ecu, did, bytes;
    double mul, div, add;
    bool sign, present;
    ChannelScale() : ecu(0), did(0), bytes(0), mul(1), div(1), add(0), sign(false), present(false) {}
};

enum { channelFileBytes = 2048 };

inline bool parseHex(const char* text, unsigned max, unsigned& out) {
    char* end = NULL;
    const unsigned long value = strtoul(text, &end, 16);
    if (!*text || *end || value < 1 || value > max) return false;
    out = unsigned(value);
    return true;
}

inline bool parseNumber(const char* text, double& out) {
    char* end = NULL;
    out = strtod(text, &end);
    return *text && !*end && out > -1e9 && out < 1e9;
}

inline bool parseLine(char* line, ChannelScale& out) {
    out = ChannelScale();
    if (!strcmp(line, "-")) return true;
    char* parts[7];
    unsigned count = 0;
    for (char* save = NULL, *token = strtok_r(line, " \t", &save); token; token = strtok_r(NULL, " \t", &save)) {
        if (count == 7) return false;
        parts[count++] = token;
    }
    unsigned bytes = 0;
    if (count != 7 || !parseHex(parts[0], 255, out.ecu) || !parseHex(parts[1], 65535, out.did)) return false;
    if (!parseHex(parts[2], 4, bytes) || !parseNumber(parts[3], out.mul) || !parseNumber(parts[4], out.div) ||
        !parseNumber(parts[5], out.add) || out.div == 0 || (strcmp(parts[6], "0") && strcmp(parts[6], "1")))
        return false;
    out.bytes = bytes;
    out.sign = parts[6][0] == '1';
    out.present = true;
    return true;
}

// exactly count lines, every one valid, and no control unit and DID twice
inline bool parseChannels(const char* text, ChannelScale* out, unsigned count) {
    char copy[channelFileBytes];
    const size_t size = strlen(text);
    if (!count || count > unsigned(maxChannels) || size >= sizeof copy) return false;
    memcpy(copy, text, size + 1);
    unsigned lines = 0;
    for (char* save = NULL, *line = strtok_r(copy, "\n", &save); line; line = strtok_r(NULL, "\n", &save)) {
        const size_t length = strlen(line);
        if (length && line[length - 1] == '\r') line[length - 1] = 0;
        if (lines == count || !parseLine(line, out[lines])) return false;
        for (unsigned j = 0; j < lines; ++j)
            if (out[lines].present && out[j].present && out[j].ecu == out[lines].ecu && out[j].did == out[lines].did)
                return false;
        ++lines;
    }
    return lines == count;
}

// false when the file is missing or wrong; the caller then keeps its built-in table
inline bool readChannels(const char* path, ChannelScale* out, unsigned count) {
    if (!path) return false;
    const int fd = open(path, O_RDONLY);
    if (fd < 0) return false;
    char text[channelFileBytes];
    size_t size = 0;
    ssize_t n;
    while (size < sizeof text && (n = read(fd, text + size, sizeof text - size)) > 0) size += size_t(n);
    close(fd);
    if (size == 0 || size >= sizeof text) return false;
    text[size] = 0;
    return parseChannels(text, out, count);
}

// takes the install's channels file in place of the built-in table; a wrong file leaves the built-in one
inline bool loadTable(const char* path) {
    ChannelScale scales[maxChannels];
    if (!readChannels(path, scales, channelCount)) return false;
    for (unsigned i = 0; i < channelCount; ++i) {
        Channel& c = loadedChannels()[i];
        c.ecu = scales[i].present ? scales[i].ecu : 0;
        c.did = scales[i].present ? scales[i].did : 0;
        c.bytes = scales[i].present ? scales[i].bytes : 0;
    }
    channelsLoaded() = true;
    return true;
}

// the reply in the unit of the diagnostic table
inline double scaled(const ChannelScale& c, unsigned raw) {
    const unsigned bits = 8 * c.bytes;
    double value = raw;
    if (c.sign && bits < 32 && (raw >> (bits - 1)) & 1) value -= double(1ull << bits);
    if (c.sign && bits == 32) value = double(int(raw));
    return value * c.mul / c.div + c.add;
}

}

#endif
