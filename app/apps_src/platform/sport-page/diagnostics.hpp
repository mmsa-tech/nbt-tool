// SPDX-License-Identifier: GPL-3.0-only
// raw diagnostic replies and the four optional display conversions
#ifndef PLATFORM_SPORT_PAGE_DIAGNOSTICS_HPP
#define PLATFORM_SPORT_PAGE_DIAGNOSTICS_HPP
#include "platform/sport-page/samples.hpp"
#include "platform/sport-page/screen.hpp"
#include "platform/sport-page/fallback.hpp"

#ifndef SPORT_PAGE_CHANNELS
#define SPORT_PAGE_CHANNELS 4
#endif
#ifndef SPORT_PAGE_RAW_LIMIT
#define SPORT_PAGE_RAW_LIMIT 65535u
#endif

namespace sport_page {
struct DidRecord {
    uint64_t stamp[sport::maxChannels];
    unsigned raw[sport::maxChannels], count, refused;

    static bool number(const char*& p, uint64_t limit, uint64_t& value) {
        if (*p < '0' || *p > '9') return false;
        value = 0;
        do {
            const unsigned digit = *p++ - '0';
            if (value > (limit - digit) / 10) return false;
            value = value * 10 + digit;
        } while (*p >= '0' && *p <= '9');
        return true;
    }

    bool parse(const char* line) {
        if (!line || strncmp(line, SPORT_DID_VERSION, sizeof SPORT_DID_VERSION - 1)) return false;
        line += sizeof SPORT_DID_VERSION - 1;
        uint64_t value;
        if (!number(line, 65535, value)) return false;
        refused = unsigned(value);
        count = 0;
        while (*line == ' ' && count < sport::maxChannels) {
            ++line;
            if (!number(line, 0x7FFFFFFFFFFFFFFFLL, stamp[count]) || *line++ != ' ') return false;
            if (!number(line, SPORT_PAGE_RAW_LIMIT, value) || (!stamp[count] && value)) return false;
            if ((refused & (1u << count)) && stamp[count]) return false;
            raw[count++] = unsigned(value);
        }
        return count == SPORT_PAGE_CHANNELS && !(refused >> count) && !strcmp(line, "\n");
    }

    bool readFile() {
        char line[sport::recordBytes];
        const int fd = open_record(files.did);
        if (fd < 0) return false;
        const ssize_t size = read(fd, line, sizeof line);
        char extra;
        const bool complete = read(fd, &extra, 1) == 0;
        close(fd);
        if (!complete || size <= 0 || size >= ssize_t(sizeof line) || memchr(line, 0, size)) return false;
        line[size] = 0;
        return parse(line);
    }

    // table: the engine's channels file, or null for the built-in N55 conversions
    void fallback(Sample* dest, uint64_t now, uint64_t since, unsigned mask, const Fallback* table = 0) const {
        const Field fields[] = {rpm, speed, coolant, oil};
        if (count < 4) return;
        for (unsigned k = 0; k < 4; ++k) {
            const Field i = fields[k];
            if (!(mask & (1u << k)) || stamp[k] < since || !recent(now, stamp[k], 2200)) continue;
            int v = scaled(i, raw[k]);
            if (table && !table->value(k, raw[k], v)) continue;
            if (allowed(i, v) && stamp[k] >= dest[i].stamp) {
                dest[i].stamp = stamp[k];
                dest[i].value = v;
            }
        }
    }
};

struct DidVisit {
    unsigned wanted, refused, notified;
    uint64_t delivered[sport::maxChannels];

    void notify(Screen& screen) {
        const unsigned pending = wanted & refused & ~notified;
        if (!pending) return;
        for (unsigned i = 0; i < sport::maxChannels; ++i)
            if (pending & (1u << i)) screen.didRefused(i);
        notified |= pending;
    }

    void collect(Screen& screen, const DidRecord& record, unsigned mask, uint64_t now, uint64_t since) {
        refused |= record.refused & mask;
        notify(screen);
        const unsigned selected = wanted & mask & ~refused;
        for (unsigned i = 0; i < record.count; ++i) {
            if (!(selected & (1u << i))) continue;
            const uint64_t stamp = record.stamp[i];
            if (stamp < since || stamp > now || stamp <= delivered[i]) continue;
            delivered[i] = stamp;
            screen.didReply(i, record.raw[i], stamp);
        }
    }
};
}
#endif
